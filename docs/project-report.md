# Project 016 — Appointment Booking Engine

**Local application verification: PASS. Publication and shared integration: pending verification.**
Personal documentation review, walkthrough and independent practice remain pending.

## Implemented endpoints and behavior

- GET /health, generated /openapi.json and local /docs.
- POST/GET /resources and GET /resources/{id}/availability for fictional resources and at most 16 eligible slots per UTC day, including occupied slots marked unavailable.
- POST/GET /appointments, GET /appointments/{id} and POST /appointments/{id}/cancel with retained history and rebooking after cancellation.
- Aware timestamps normalized to UTC; half-open 30-minute slots from 09:00 to 17:00 every day and inclusive now-to-now-plus-30-days start eligibility.
- Bounded ascending-ID lists, combined resource/active appointment filters, atomic same-slot conflict prevention and preserved first cancellation timestamps.

## Database, architecture and safety

FastAPI routes and bounded Pydantic models call a booking service with an injected UTC clock. Resources and appointments use SQLite foreign keys and a partial unique active resource/start index. Scoped transactions protect booking and cancellation; explicit owned-database checks and sanitized HTTP boundaries support local operation.

- Use fixed half-open 30-minute UTC slots on every calendar day, avoiding implicit local timezone or holiday assumptions.
- Combine BEGIN IMMEDIATE booking with partial uniqueness over uncancelled resource/start pairs; retain cancellation history.
- Return only future/in-horizon availability slots, including occupied eligible slots with available=false; enforce date and instant bounds separately.
- Require explicit owned-database initialization, bind to 127.0.0.1, cap request bodies at 16 KiB and use fictional resources only.

## Actual quality evidence

| Check | Actual result |
|---|---|
| Ruff lint / formatting | Passed |
| Automated pytest tests | 49 passed |
| Statement coverage | 448/499 = 89.78% |
| Branch coverage | 80/104 = 76.92% |
| Combined coverage | 87.56% |
| Dependency consistency | No broken requirements |
| Vulnerability audit | Zero known findings across 53 pinned dependencies |
| Source distribution / wheel | Built successfully |
| Clean installed wheel | Passed outside the source checkout; isolated import and both entry points |
| Installed loopback HTTP smoke | Passed with actual local servers |

Tests verify exact inclusive now and 30-day horizon boundaries, UTC offset normalization, operating-hour/alignment rules, clipped availability and occupied flags, cancellation idempotence and rebooking, independent resources/adjacent slots, synchronized same-slot reservations (201 and 409), booking/cancellation rollback, filtered pagination and restart persistence.


Actual clean installed-wheel HTTP demo verified a fictional resource, a +03:00 input normalized to a 09:00 UTC slot, duplicate-slot rejection (409), repeated cancellation preserving its timestamp, rebooking with a new ID, combined resource/active filtering, invalid 17:00 and misaligned 09:15 slots (422), and missing appointment (404). Installed assertions checked all 16 initial slots and availability changes across booking/cancellation.

See [verification.md](verification.md), [actual HTTP transcript](demo.txt) and
[demonstration image](demo.png). These results use synthetic data only.

## Learning artifacts and reserved challenge

Read [architecture.md](architecture.md) and [learning-guide.md](learning-guide.md).
The guide contains source-reading order, explanations, prediction/debugging
exercises and interview questions.

Reserved change: **Add atomic appointment rescheduling that preserves the original appointment if the requested replacement slot is unavailable.** It is deliberately not implemented.
No personal learning completion is claimed.

## Draft résumé evidence

Built a local FastAPI booking engine with UTC slot validation, computed availability, transactional conflict prevention and idempotent cancellation preserving history. Verified with 49 automated tests, including synchronized competing reservations and transaction rollback, plus a clean installed-wheel loopback demo; personal learning remains pending.

Review this wording against personal understanding before using it. It describes
implemented evidence, not personal mastery or production experience.

## Limitations and release status

Trusted local synthetic use only; no authentication, real calendars, patient data, payments, notifications, local holiday rules, variable durations, public backend, automatic migrations, backups or retained-data quota. Availability is a snapshot and active means uncancelled, including past appointments. SQLite serializes writers; file checks do not eliminate hostile filesystem races. Rescheduling remains unimplemented.

Intended authorized repository: [davidkairu1999/016-appointment-booking-engine](https://github.com/davidkairu1999/016-appointment-booking-engine).
No local application blocker remains. Actual publication, matching CI, portfolio
deployment/live checks and index synchronization will be recorded after verification.
