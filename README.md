# Project 016 — Appointment Booking Engine

A local FastAPI service for fictional resources and fixed UTC appointment slots.
SQLite transactions and a partial unique index prevent two active bookings for
the same resource/slot. Cancellation keeps history and permits later rebooking.

Quality and release evidence are recorded in [verification](docs/verification.md)
and the [project report](docs/project-report.md). Documentation review, personal
walkthrough and independent practice remain **pending**.

## Install and run

Use Python 3.12 from the repository root:

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
python -m pip install --no-build-isolation -e .
booking-engine --version
mkdir -p .local-data
booking-engine init-db --database "$PWD/.local-data/bookings.sqlite3"
booking-engine serve --database "$PWD/.local-data/bookings.sqlite3" --port 8016
```

Initialization exclusively creates a new owned database and refuses existing
files, even empty ones. Later starts reuse the path with `serve`, which never
creates missing databases or adopts unrelated ones. The launcher binds only to
`127.0.0.1`, defaults to `8016` and accepts ports `1024`–`65535`. Stop with Ctrl-C.
The module entry point is `python -m booking_engine`.

Local documentation: <http://127.0.0.1:8016/docs>.
Generated schema: <http://127.0.0.1:8016/openapi.json>.
FastAPI, Pydantic and Uvicorn are runtime dependencies; SQLite uses Python's
standard library. The development requirements pin the dependency environment.

For a separate wheel installation:

```bash
python -m build --no-isolation
python3.12 -m venv .qa/wheel-venv
.qa/wheel-venv/bin/python -m pip install --constraint requirements-dev.txt dist/project100_appointment_booking_engine-1.0.0-py3-none-any.whl
.qa/wheel-venv/bin/python -m booking_engine --version
```

## Try a fictional booking

With a fresh database and the server running, use another terminal. The example
calculates tomorrow's UTC date so the request stays inside the booking horizon:

```bash
curl -i http://127.0.0.1:8016/health
curl -i -X POST http://127.0.0.1:8016/resources \
  -H 'Content-Type: application/json' -d '{"name":"Fictional Room A"}'
booking_date="$(python -c 'from datetime import UTC, datetime, timedelta; print((datetime.now(UTC) + timedelta(days=1)).date())')"
curl -i "http://127.0.0.1:8016/resources/1/availability?date=$booking_date"
curl -i -X POST http://127.0.0.1:8016/appointments \
  -H 'Content-Type: application/json' \
  -d "{\"resource_id\":1,\"starts_at\":\"${booking_date}T09:00:00Z\"}"
curl -i 'http://127.0.0.1:8016/appointments?resource_id=1&active=true&limit=10&offset=0'
curl -i -X POST http://127.0.0.1:8016/appointments/1/cancel
curl -i -X POST http://127.0.0.1:8016/appointments/1/cancel
```

Use returned IDs for an existing database. Repeating cancellation preserves the
first cancellation timestamp. Booking the same slot again creates a new appointment
ID while retaining the cancelled record. [The demo transcript](docs/demo.txt)
contains actual synthetic execution.

## Slot and time rules

- Slots last 30 minutes and occupy a half-open interval `[starts_at, ends_at)`.
  Adjacent slots can therefore coexist.
- Operating hours are **09:00–17:00 UTC on every calendar day**, including weekends;
  there is no holiday calendar. Valid start times are 09:00 through 16:30 at
  half-hour boundaries, with zero seconds and microseconds.
- Input timestamps must be timezone-aware and are normalized to UTC before these
  rules are applied. Clients cannot supply an end time.
- Eligibility is the inclusive rolling start-time bound
  `now <= starts_at <= now + 30 days`. Past starts and starts beyond that instant
  are rejected. The horizon constrains the start, not the end, of a slot.
- The injected clock supplies UTC time for deterministic tests; availability is a
  snapshot and does not reserve a slot.

## API contract

| Method and path | Behavior | Success |
| --- | --- | --- |
| `GET /health` | Checks database access | `200` |
| `POST /resources` | Creates a fictional resource | `201` |
| `GET /resources` | Lists resources | `200` |
| `GET /resources/{id}/availability?date=YYYY-MM-DD` | Lists eligible slots with occupancy | `200` |
| `POST /appointments` | Atomically books a resource/slot | `201` |
| `GET /appointments` | Lists appointment history | `200` |
| `GET /appointments/{id}` | Returns one appointment | `200` |
| `POST /appointments/{id}/cancel` | Cancels without deleting history | `200` |

Resource creation accepts only `name`, trimmed printable text of 1–100 characters.
Names are unique after trimming, with case-sensitive comparison. Resource responses
contain `id`, `name` and UTC `created_at`.

Booking accepts a strict positive integer `resource_id` up to SQLite's signed
64-bit maximum and an aware ISO timestamp `starts_at`. The timestamp must be a
string of at most 40 characters with an uppercase `T` separating date and time;
naive values and numeric timestamps are rejected. Responses
contain `id`, `resource_id`, `starts_at`, `ends_at`, `created_at` and nullable
`cancelled_at`, all timestamps normalized to UTC. Cancellation needs no body.
An active appointment has `cancelled_at: null`; repeating cancellation returns the
same first timestamp rather than deleting or rewriting history.
Cancellation is allowed after a slot has passed; no automatic completion state is
introduced.

Availability accepts a UTC calendar date from today through the date containing
`now + 30 days`, inclusive; dates outside that range return `422`. Its response is
`{"resource_id":...,"date":...,"items":[...]}`. Each item contains `starts_at`,
`ends_at` and `available`. Only eligible starts are included, at most 16 per day.
Occupied eligible slots remain in the list with `available: false`; past or
beyond-horizon starts are omitted. A valid date can therefore return no slots.

Resource and appointment lists use `items`, `total`, `limit` and `offset`, ordered
by ascending ID. Limit defaults to 20 (1–100), offset to zero (0–10,000). Appointment
filters `resource_id` and `active` combine with `AND`; active means not cancelled,
not necessarily a future appointment. The total counts matching rows before
pagination. Unexpected input fields and unsupported query parameters are rejected.

Missing resources/appointments return `404`; duplicate resource names and occupied
active slots return `409`; invalid values/time rules return `422`. Errors use
`{"error":{"code":"...","message":"..."}}`. Bodies over 16 KiB return `413`,
unavailable storage returns `503` and unexpected errors generic `500`, without
echoing submitted values, SQL or local paths.

## Verify and study

```bash
mkdir -p .qa
python -m ruff check .
python -m ruff format --check .
python -m pytest --cov=booking_engine --cov-branch --cov-report=term-missing --cov-report=json --cov-report=xml
python -m pip check
python -m pip_audit --disable-pip --no-deps -r requirements-dev.txt
python -m build --no-isolation
python scripts/verify_wheel.py
# Optional: capture a fresh synthetic demonstration.
python scripts/demo.py --output .qa/demo.txt
```

Actual test counts, coverage, audits, installed-wheel smoke and published CI appear
in verification. Read [architecture](docs/architecture.md) for atomic booking and
partial uniqueness, and [the learning guide](docs/learning-guide.md) for source
order, exercises and the reserved challenge.

This educational service has no authentication, real calendars, patient data,
payments, notifications, local-time holiday rules, variable appointment durations,
public deployment, automatic migration, backups or retained-data quota. SQLite
serializes writers; file checks reduce accidental misuse and do not defeat hostile
local filesystem races. The independent challenge—**atomic rescheduling that
preserves the original booking when the replacement is unavailable**—remains
unimplemented. All personal learning is pending. Code uses the [MIT license](LICENSE).
