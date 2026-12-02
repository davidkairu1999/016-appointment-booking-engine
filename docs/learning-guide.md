# Learning guide — Appointment Booking Engine

Documentation review, personal walkthrough and independent practice are all
**pending**. The release is material to study, not evidence of personal mastery.

## New concepts

| Concept | Example |
| --- | --- |
| Aware timestamp | An input offset identifies an instant that can be converted to UTC |
| Half-open interval | 09:00–09:30 and 09:30–10:00 can be adjacent without overlap |
| Rolling horizon | Eligibility ends at exactly the current instant plus 30 days |
| Snapshot availability | A free slot may be booked by another request before you submit |
| Partial uniqueness | Only uncancelled bookings must have a unique resource/start pair |
| Idempotent cancellation | Repetition keeps the first timestamp and retained history |

## Source-reading order

1. Run the README's fictional resource/booking sequence with a temporary database.
2. Read `src/booking_engine/models.py`: identify aware input, resource names, IDs,
   query models and server-controlled timestamps.
3. Read `service.py`: trace UTC conversion, slot alignment, horizon checks and
   availability generation before reading booking/cancellation.
4. Read `database.py`: inspect the foreign key, partial unique index and transaction
   lifecycle. Explain why cancelled history does not block rebooking.
5. Read `app.py`, then `http_support.py` and `cli.py`: connect business outcomes to
   HTTP status, bounded errors and explicit local configuration.
6. Read tests and scripts: find fake clocks, synchronized competing requests,
   rollback, clean-wheel execution and the actual synthetic demonstration.

## Prediction exercises

Write expected results before running isolated synthetic cases with a fake clock.

1. Convert an aware non-UTC timestamp into UTC before deciding whether it falls
   within 09:00–17:00. Why would checking its displayed local hour be wrong?
2. Compare starts at 08:30, 09:00, 16:30 and 17:00 UTC. Which are valid slots?
3. Add one second or microsecond to an otherwise aligned start. Predict validation.
4. Set `now` exactly to a slot start. Is booking allowed? What changes one
   microsecond later?
5. Compare a start exactly at `now + 30 days` with one just beyond it. Does the
   horizon constrain the slot's start or end?
6. Request today's availability after operating hours. Why can a valid date have
   no returned slots?
7. Book an eligible slot and read availability again. Is that slot omitted or
   returned with `available: false`?
8. Book adjacent slots for one resource, then the same start for a second resource.
   Which combinations should conflict?
9. Cancel twice while advancing the clock. Predict the retained cancellation time.
10. Rebook a cancelled slot. What happens to IDs and old history?

## Debugging exercises

1. **Naive input:** locate rejection of a timestamp without an offset. Explain why
   silently guessing a timezone would change the business rules.
2. **Horizon date versus instant:** inspect both availability's date-range check
   and per-slot filtering. A valid date does not make every start eligible.
3. **Stale availability:** model two clients reading the same free slot, then
   booking it. Find the transaction/constraint that chooses one winner.
4. **Partial index:** inspect its predicate. Predict what an unconditional unique
   index would do to rebooking after cancellation.
5. **Cancellation repetition:** find the branch that avoids replacing the first
   timestamp. Use a fake clock rather than sleep to test it.
6. **Rollback:** inspect a failed booking transaction through another connection
   and verify that no partially created appointment remains.
7. **Concurrency:** find the test synchronization around competing requests and
   explain why a sleep cannot reliably prove simultaneous contention.
8. **Installed execution:** inspect the external working directory and isolated
   import in the wheel verifier. Explain the packaging failure it can detect.

## Interview questions

- What is the difference between an aware timestamp, its offset and a UTC instant?
- Why use half-open intervals for adjacent appointments?
- Why does a unique start time work for this fixed-slot design but not arbitrary
  overlapping intervals?
- How does the rolling start horizon differ from a calendar-day cutoff?
- Why must booking recheck state after availability has been read?
- What does the partial unique index exclude, and why?
- Why preserve cancelled records instead of deleting them?
- How do transactions and constraints cooperate during competing requests?
- What does active mean for an appointment whose start is already in the past?
- Which assumptions would change for real calendars or daylight-saving hours?

## Reserved independent challenge — unimplemented

Add atomic appointment rescheduling. If the replacement slot is unavailable, the
original appointment must remain unchanged. Define whether a successful move
changes one row or creates linked history, and document repeated requests and
same-slot behavior.

Validate the new resource/time with the existing rules and perform related state
changes in one transaction. Do not cancel the original in a separately committed
step before discovering a conflict. Add focused tests for successful movement,
occupied replacement, invalid times, missing IDs, same-slot behavior, rollback and
concurrent competing reschedules. Use synthetic resources and injected clocks.

Run the quality and installed-wheel checks and explain your design before marking
independent practice complete. Rescheduling is absent from the current service.

| Personal activity | Status |
| --- | --- |
| Documentation review | Pending |
| Source walkthrough | Pending |
| Independent rescheduling change | Pending |

**Implemented** describes verified engineering delivery. **Completed** requires
genuine verification of the personal activities above.

Primary references: [Python datetime](https://docs.python.org/3.12/library/datetime.html),
[SQLite transactions](https://www.sqlite.org/lang_transaction.html) and
[partial indexes](https://www.sqlite.org/partialindex.html).
