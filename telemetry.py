"""Offline fleet telemetry replay. Python standard library only."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path

FIELDS = {"event_id", "vehicle", "ts", "coolant_c", "rpm"}

def parse(raw):
    if not isinstance(raw, dict) or set(raw) != FIELDS:
        raise ValueError("unexpected fields")
    for f in ("event_id", "vehicle", "ts"):
        if not isinstance(raw[f], str) or not raw[f].strip():
            raise ValueError(f"invalid {f}")
    for f, low, high in [("coolant_c", -40, 160), ("rpm", 0, 14000)]:
        n = raw[f]
        if type(n) not in (int, float) or not low <= n <= high:
            raise ValueError(f"invalid {f}")
    ts = datetime.fromisoformat(raw["ts"].replace("Z", "+00:00"))
    if ts.tzinfo is None:
        raise ValueError("timestamp must have an offset")
    return {**raw, "ts": ts.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")}

def replay(events):
    """First valid arrival wins IDs; accepted observations replay in event-time order."""
    accepted, rejected, duplicates, conflicts = {}, 0, 0, 0
    for raw in events:
        try:
            e = parse(raw)
        except (ValueError, TypeError, OverflowError):
            rejected += 1
            continue
        old = accepted.get(e["event_id"])
        if old is not None:
            if old == e:
                duplicates += 1
            else:
                conflicts += 1
            continue
        accepted[e["event_id"]] = e
    ordered = sorted(accepted.values(), key=lambda e: (datetime.fromisoformat(e["ts"].replace("Z", "+00:00")), e["vehicle"], e["event_id"]))
    state, alerts = {}, []
    for e in ordered:
        dt = datetime.fromisoformat(e["ts"].replace("Z", "+00:00"))
        last, count, active = state.get(e["vehicle"], (None, 0, False))
        if last is not None and dt == last:
            continue
        if last is not None and (dt - last).total_seconds() > 45:
            count = 0
            active = False
        if e["coolant_c"] < 105:
            count, active = 0, False
        elif e["coolant_c"] < 110 or e["rpm"] < 800:
            count = 0
        else:
            count += 1
            if count == 3 and not active:
                alerts.append({"vehicle": e["vehicle"], "ts": e["ts"], "event_id": e["event_id"], "rule": "sustained_high_coolant", "coolant_c": e["coolant_c"]})
                active = True
        state[e["vehicle"]] = (dt, count, active)
    return {"accepted": len(ordered), "rejected": rejected, "duplicate": duplicates,
            "conflict": conflicts, "events": ordered, "alerts": alerts}

def lambda_handler(event, context):
    """Lambda direct-invocation-shaped adapter; no cloud clients or writes."""
    if not isinstance(event, dict) or not isinstance(event.get("events"), list):
        raise ValueError("expected an events array")
    return replay(event["events"])

def fixture():
    def event(v, t, c, rpm=1800):
        return {"vehicle": v, "event_id": f"{v}-{t:02}", "ts": f"2026-06-08T10:{t//60:02}:{t%60:02}Z", "coolant_c": c, "rpm": rpm}
    a = [event("Fleet-A", t, c) for t,c in [(0,91),(15,111),(30,112),(45,113),(60,115),(75,102),(90,96)]]
    b = [event("Fleet-B", t, c) for t,c in [(0,94),(15,95),(30,115),(45,98),(60,99),(75,97),(90,95)]]
    c = [event("Fleet-C", t, 115, 0) for t in (0,15,30)]
    return [a[3], *a[:3], *a[4:], *b, *c, dict(a[3]), {**a[3], "rpm": 2000}, {"invalid": True}]

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=Path, help="JSON file with events array; defaults to synthetic fixture")
    parser.add_argument("--snapshot", type=Path)
    args = parser.parse_args()
    result = lambda_handler(json.loads(args.input.read_text()) if args.input else {"events": fixture()}, None)
    report = json.dumps(result, sort_keys=True, indent=2, allow_nan=False) + "\n"
    if args.snapshot:
        args.snapshot.write_text(report, encoding="utf-8")
    else:
        print(report, end="")
