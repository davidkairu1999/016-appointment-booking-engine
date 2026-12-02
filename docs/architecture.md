# Architecture — Appointment Booking Engine

## Layers and resource model

FastAPI routes in `app.py` use `models.py` for bounded request/response contracts.
`service.py` implements slot generation, booking and cancellation. `database.py`
owns file/schema verification and scoped transactions; `http_support.py` handles
bounded bodies and sanitized errors. The factory accepts an initialized database
path and an injectable aware clock. The CLI serves only on `127.0.0.1`.

| Table | Purpose |
| --- | --- |
| `resources` | Stable ID, unique case-sensitive trimmed fictional name, UTC creation time |
| `appointments` | Resource foreign key, start/end instants, creation time and nullable cancellation time |

Foreign keys are enabled per connection. A partial unique index on resource and
start time includes only uncancelled appointments. This preserves cancelled rows
while allowing another active booking at their former slot. SQLite documents
[partial unique indexes](https://www.sqlite.org/partialindex.html) as a way to
enforce uniqueness over a subset of rows.

## Exact temporal rules

All business rules use UTC after converting aware input. Slots last exactly 30
minutes and are half-open: the ending instant is not occupied by the earlier
appointment. Starts are aligned to 09:00, 09:30, ... 16:30, with zero seconds and
microseconds; ends cannot exceed 17:00. Every calendar day uses the same hours.

Eligibility is `now <= start <= now + timedelta(days=30)`, inclusive at both
boundaries. This is a rolling duration rather than “the next 30 calendar dates.”
The start determines eligibility; a last eligible slot may end after the horizon
instant. Equal-start bookings for different resources are independent.

Fixed duration and common alignment mean distinct valid start slots on one
resource do not overlap. That is why uniqueness on `(resource_id, starts_at)`
suffices here. It would not solve arbitrary interval overlap if durations or
alignment became configurable.

## Availability is a snapshot

The requested `date` is a UTC calendar date between today and the horizon's date,
inclusive. Out-of-range dates return `422`. The service generates that day's
candidate slots, keeps only starts meeting the rolling bound and checks active
appointments for occupancy. It returns at most 16 ordered slots; occupied ones
remain visible with `available: false`. A valid date can have an empty result.

Availability does not reserve anything. Another request can book after a client
reads the list, so booking rechecks the actual transaction state. Clients must
handle a later `409` rather than treating an earlier `available: true` as a lock.

## Booking and cancellation transactions

Booking starts a `BEGIN IMMEDIATE` mutation, reads the clock after acquiring it,
validates the resource and slot, and inserts under the active-slot uniqueness
constraint. This avoids deciding eligibility using a timestamp captured before
waiting for the writer lock. SQLite
serializes writers, and the constraint prevents two active records for the same
resource/start. A competing request receives a conflict; failures roll back before
connection closure. Values are bound SQL parameters.

Cancellation reads the appointment and records its first cancellation time in a
write transaction. Repetition preserves that timestamp and history. The cancelled
row no longer participates in active-slot uniqueness, so rebooking creates a new
ID while leaving the old record intact. “Active” means uncancelled; passage of time
does not automatically cancel or remove an appointment.

These transactions protect local stored state, not exactly-once response delivery
or a reservation in an external calendar. There is no integration with real
calendars, notifications, payment providers or patient systems.

## Persistence and boundary safety

Each synchronous operation creates, uses and closes one SQLite connection. Reads
use `BEGIN` with `query_only`; writes use `BEGIN IMMEDIATE`. Foreign keys and a
5,000 ms busy timeout are set per connection. Count and page queries share a read
snapshot, while separate requests can observe subsequent changes. Lists use ID
ordering, limit 1–100 and offset 0–10,000.

Initialization exclusively creates a new owner-only `0600` file, refusing existing
targets and reserved companion paths. Opening checks application ID `0x50313010`,
schema version `1` and exact schema using a read-only connection. Operations
recheck file safety and device/inode identity before read/write opening without
implicit creation. Paths reject traversal and symlink parents; files must be
regular, singly linked and, on POSIX, current-user-owned with owner-only access.
The containing directory must remain under a trusted operator's control.

Bodies are capped at 16 KiB before model validation, including streamed bodies.
Unknown model fields and unsupported query parameters are rejected. Public errors
use static JSON messages rather than submitted values, SQL details or paths. The
launcher disables access logs and binds to loopback.

## Trade-offs and verification

UTC-only fixed slots make conflict rules explicit and tests deterministic. They do
not model local daylight-saving schedules, holidays, variable durations or real
resource calendars. SQLite has one writer at a time, no distributed reservation
coordination and no retained-data quota in this application. File checks reduce
accidental misuse but do not eliminate hostile filesystem races.

Verification should cover exact start/horizon boundaries, timezone conversion,
adjacent slots, independent resources, concurrent same-slot requests, rollback,
cancellation repetition and rebooking. Fake clocks replace sleeps. Actual results
belong in verification, alongside packaging and installed-loopback evidence.

Atomic rescheduling is intentionally absent. The independent challenge must keep
the original appointment unchanged if the requested replacement cannot be booked.

Primary references: [SQLite transactions](https://www.sqlite.org/lang_transaction.html),
[foreign keys](https://www.sqlite.org/foreignkeys.html),
[Python datetime](https://docs.python.org/3.12/library/datetime.html) and
[Python sqlite3](https://docs.python.org/3.12/library/sqlite3.html).
