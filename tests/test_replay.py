import unittest
from telemetry import fixture, lambda_handler, parse, replay

class ReplayTests(unittest.TestCase):
    def test_golden_fixture(self):
        r = lambda_handler({"events": fixture()}, None)
        self.assertEqual((r["accepted"], r["rejected"], r["duplicate"], r["conflict"]), (17, 1, 1, 1))
        self.assertEqual([a["event_id"] for a in r["alerts"]], ["Fleet-A-45"])
        self.assertEqual(r["alerts"][0]["ts"], "2026-06-08T10:00:45Z")

    def test_timezone_equivalence(self):
        e = fixture()[0]
        alt = {**e, "ts": "2026-06-08T15:30:45+05:30"}
        self.assertEqual(parse(e), parse(alt))
        self.assertEqual(replay([e, alt])["duplicate"], 1)

    def test_invalid_observation_does_not_reserve_id(self):
        e = fixture()[0]
        result = replay([{**e, "rpm": True}, e, {**e, "coolant_c": float("nan")}, {**e, "ts": "2026-06-08T10:00:45"}])
        self.assertEqual((result["accepted"], result["rejected"]), (1, 3))

    def test_gap_and_same_time_do_not_accumulate(self):
        e = fixture()[0]
        rows = [{**e, "event_id": str(i), "ts": t}
                for i,t in enumerate(("2026-06-08T10:00:00Z","2026-06-08T10:00:00Z","2026-06-08T10:00:15Z","2026-06-08T10:02:15Z"))]
        self.assertEqual(replay(rows)["alerts"], [])

    def test_recovery_rearms(self):
        e = fixture()[0]
        rows = [{**e, "event_id": str(i), "ts": f"2026-06-08T10:00:{i*5:02}Z", "coolant_c": c}
                for i,c in enumerate([114,114,114,114,103,114,114,114])]
        self.assertEqual([a["event_id"] for a in replay(rows)["alerts"]], ["2","7"])

    def test_bad_payload(self):
        with self.assertRaises(ValueError):
            lambda_handler({"events": "abc"}, None)
