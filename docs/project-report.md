# Project 016/100 — Appointment Booking Engine

**Result: PASS. Curriculum status: Implemented. Personal learning: pending.**

This report records verified application publication and the consolidated 011–020 portfolio/index integration. It does not claim personal mastery or completion. Local verification: 2026-12-02T07:04:31.558326+00:00. Live portfolio verification: 2026-12-02T08:04:35.912Z.

## Repository and verified application release

- Public repository: [016-appointment-booking-engine](https://github.com/davidkairu1999/016-appointment-booking-engine). Owner: `davidkairu1999`; default branch: `main`.
- Application release SHA: `bcb37e0cef2d29d671e3fa3443f01d7747fe6bd5`.
- Matching successful application CI: [run 46829794846](https://github.com/davidkairu1999/016-appointment-booking-engine/actions/runs/46829794846).
- Published file hashes matched the local release tree; the release working tree was clean and synchronized.

This report is an evidence-only follow-up to that tested application release. The consolidated batch handoff records the final report commit and its matching CI after publication.

## Implemented endpoints and features

- GET /health, generated /openapi.json and local /docs.
- POST/GET /resources and GET /resources/{id}/availability for fictional resources and at most 16 eligible slots per UTC day, including occupied slots marked unavailable.
- POST/GET /appointments, GET /appointments/{id} and POST /appointments/{id}/cancel with retained history and rebooking after cancellation.
- Aware timestamps normalized to UTC; half-open 30-minute slots from 09:00 to 17:00 every day and inclusive now-to-now-plus-30-days start eligibility.
- Bounded ascending-ID lists, combined resource/active appointment filters, atomic same-slot conflict prevention and preserved first cancellation timestamps.

## Architecture, data design and safety

FastAPI routes and bounded Pydantic models call a booking service with an injected UTC clock. Resources and appointments use SQLite foreign keys and a partial unique active resource/start index. Scoped transactions protect booking and cancellation; explicit owned-database checks and sanitized HTTP boundaries support local operation.

- Use fixed half-open 30-minute UTC slots on every calendar day, avoiding implicit local timezone or holiday assumptions.
- Combine BEGIN IMMEDIATE booking with partial uniqueness over uncancelled resource/start pairs; retain cancellation history.
- Return only future/in-horizon availability slots, including occupied eligible slots with available=false; enforce date and instant bounds separately.
- Require explicit owned-database initialization, bind to 127.0.0.1, cap request bodies at 16 KiB and use fictional resources only.

## Engineering challenges

- Making timezone conversion, slot alignment and inclusive rolling-horizon boundaries explicit and deterministic.
- Preventing competing reservations for the same resource/start while permitting adjacent slots and independent resources.
- Retaining cancelled history without preventing rebooking, and distinguishing availability snapshots from reservations.

## Actual verification

| Check | Actual result |
|---|---|
| Python / packaging | Python 3.12; independent src package; console and module entry points |
| Automated tests | 49 passed |
| Statement coverage | 448/499 = 89.78% |
| Branch coverage | 80/104 = 76.92% |
| Combined coverage | 87.56% |
| Ruff lint and formatting | Passed |
| Dependency consistency | Passed |
| Pinned dependency audit | Zero known findings across 53 dependencies at execution time |
| Source distribution and wheel | Built successfully |
| Clean installed wheel outside checkout | Passed; isolated import and both entry points |
| Installed loopback HTTP demonstration | Passed, including expected negative outcomes |

Tests verify exact inclusive now and 30-day horizon boundaries, UTC offset normalization, operating-hour/alignment rules, clipped availability and occupied flags, cancellation idempotence and rebooking, independent resources/adjacent slots, synchronized same-slot reservations (201 and 409), booking/cancellation rollback, filtered pagination and restart persistence.


Actual clean installed-wheel HTTP demo verified a fictional resource, a +03:00 input normalized to a 09:00 UTC slot, duplicate-slot rejection (409), repeated cancellation preserving its timestamp, rebooking with a new ID, combined resource/active filtering, invalid 17:00 and misaligned 09:15 slots (422), and missing appointment (404). Installed assertions checked all 16 initial slots and availability changes across booking/cancellation.

The [actual HTTP transcript](demo.txt) and [rendered demonstration](demo.png) use synthetic fixtures. Tests use only in-process or owned loopback services. Coverage measures in-process paths; installed subprocess checks are recorded separately. Dependency auditing is time-specific and does not guarantee future vulnerability absence. See [verification.md](verification.md) for reproducible evidence and observed dependency warnings.

## Shared publication evidence

- Portfolio commit: `d1c5e692689a43611433dc12d4ea55333dbfb836`.
- Successful validation/deployment: [run 46837738101](https://github.com/davidkairu1999/davidkairu1999.github.io/actions/runs/46837738101).
- Local checks: npm ci, lint, TypeScript, 73 unit/component tests, production build and 20 browser/accessibility tests passed.
- [Live portfolio](https://davidkairu1999.github.io/#project100): all ten new records rendered Implemented with their verified source links and matching demonstration-image hashes. No browser errors or external browser requests were observed.
- Master index commit: `7d666495f7c0a36f7cf656879f1cf01423058bc4`. [Published index](https://github.com/davidkairu1999/project100-index): remote README bytes matched the local file.
- Curriculum totals: **20 Implemented / 100; 0 Completed / 100**. Project 000 is excluded.
- Original 100 IDs, titles, levels and ordering were preserved, along with earlier progress records and learning flags. Projects 001–010, ancestor/profile repositories, global Git/authentication configuration and unrelated projects were not modified by this batch.

## Learning artifacts and reserved independent practice

Read [architecture.md](architecture.md), [learning-guide.md](learning-guide.md), [verification.md](verification.md) and [demo.txt](demo.txt). The guide contains concepts, source-reading order, prediction/debugging exercises and interview questions.

Reserved challenge: **Add atomic appointment rescheduling that preserves the original appointment if the requested replacement slot is unavailable.** This feature is deliberately unimplemented.

Documentation review, personal code walkthrough and independently implemented change remain **pending**; corresponding portfolio flags remain false.

## Draft résumé evidence

Built a local FastAPI booking engine with UTC slot validation, computed availability, transactional conflict prevention and idempotent cancellation preserving history. Verified with 49 automated tests, including synchronized competing reservations and transaction rollback, plus a clean installed-wheel loopback demo; personal learning remains pending.

Review this draft against personal understanding before using it. It records implemented evidence, not independent mastery or production experience.

## Limitations and blockers

Trusted local synthetic use only; no authentication, real calendars, patient data, payments, notifications, local holiday rules, variable durations, public backend, automatic migrations, backups or retained-data quota. Availability is a snapshot and active means uncancelled, including past appointments. SQLite serializes writers; file checks do not eliminate hostile filesystem races. Rescheduling remains unimplemented.

No application, publication or shared-integration blocker remains. Personal learning and the reserved challenge remain pending. Project 021 was not started.
