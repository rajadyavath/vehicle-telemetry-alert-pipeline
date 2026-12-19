# Vehicle Telemetry Alert Pipeline

An automotive data engineering portfolio project. Replay synthetic fleet coolant
and engine-speed observations, validate the records, and explain which ones would
trigger a sustained-temperature alert. No cloud account, dependencies, credentials,
paid services, sensors, or actual vehicle data are required.

[Open the public replay](https://rajadyavath.github.io/vehicle-telemetry-alert-pipeline/) · [Architecture](#architecture)

## Run it

Use Python 3.11 or later from the repository root:

```sh
python -m unittest discover -s tests -v
python telemetry.py --snapshot site/snapshot.json
python -m http.server 8000 --bind 127.0.0.1 --directory site
```

Open http://127.0.0.1:8000 and switch between vehicles. For custom input, pass
`--input telemetry.json` with an object containing an `events` array. Each row
contains an event ID, vehicle identifier, offset-aware ISO timestamp, coolant in
degrees Celsius, and engine RPM; the field names are in `telemetry.py`.

## Architecture

```mermaid
flowchart LR
    F[Synthetic event arrivals] --> V[Validate shape and sensor bounds]
    V --> D[Deduplicate or flag conflicting event IDs]
    D --> E[Normalize UTC and sort by event time]
    E --> A[Per-vehicle persistence and re-arm rule]
    A --> J[Deterministic JSON snapshot]
    J --> P[Static browser trace and alerts]
```

First valid arrival wins an event ID. Repeated identical payloads and conflicting
payloads are counted separately. Sorting by UTC timestamps handles mixed arrival
order for an offline batch. For the same vehicle and timestamp, the alert logic
uses the lexically first event ID to avoid treating simultaneous readings as time
persistence. Accepted rows remain visible in the audit trace.

The detection rule requires three consecutive distinct readings at or above
110 °C with RPM at least 800, no gap over 45 seconds, and emits one alert per
episode. Cooling below 105 °C or a 45+ second data gap resets episode state. An
isolated hot spike and high sensor readings while the engine is off do not alert.

**Generated fixture result:** 17 accepted rows, one invalid row, one exact repeat,
one conflicting repeat, and one alert (Fleet-A, 10:00:45 UTC). The six local tests
cover the golden replay, time-zone normalization, validation, simultaneous
readings and gaps, recovery, and malformed input.

## Verified replay evidence

![Fleet-A coolant trace and the alert generated at 10:00:45 UTC](docs/replay-evidence.svg)

The chart plots Fleet-A readings from a regenerated fixture, not live sensor readings or a dashboard mock-up. The third qualifying reading triggered the alert; the single hot sample and engine-off samples did not. The public dashboard reads saved JSON and does not accept live event uploads.

### Boundaries and a possible AWS mapping

The thresholds are illustrative and not calibrated for any real vehicle. Sustained
sensor bias could false alarm; sparse sampling, heat soak after shutdown, or
operating modes below 800 RPM could be missed. A three-sample rule is not a fixed
duration, and missing data can re-arm an episode. The fixture demonstrates
behaviors but does not measure real-world accuracy. No real vehicle controls or
driver warnings are connected.

The included `telemetry.lambda_handler(event, context)` accepts a synthetic direct
invocation payload locally. A future AWS version could land raw records in S3,
invoke normalization/replay from Lambda, and use DynamoDB conditional writes for
idempotent event and alert keys. A production variant needs explicit bounded
lateness, durable per-vehicle state, collision handling, retries, and controls on
access, retention, and cost. No AWS resources were provisioned and the Lambda
adapter is not an S3 event integration. GitHub Pages serves only generated static
files. Enable Pages with **GitHub Actions** as the source to activate the workflow.
