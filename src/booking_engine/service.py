"""Fixed UTC slots, atomic reservations and retained cancellation history."""

import sqlite3
from collections.abc import Callable
from datetime import UTC, date, datetime, time, timedelta

from .database import Database
from .models import AppointmentCreate, AppointmentQuery, Pagination, ResourceCreate

SLOT_LENGTH = timedelta(minutes=30)
BOOKING_HORIZON = timedelta(days=30)
OPENING_HOUR = 9
CLOSING_HOUR = 17


def utcnow() -> datetime:
    return datetime.now(UTC)


class BookingError(Exception):
    def __init__(self, status_code: int, message: str):
        super().__init__(message)
        self.status_code = status_code
        self.message = message


def _resource(connection: sqlite3.Connection, resource_id: int) -> dict:
    row = connection.execute(
        "SELECT id, name, created_at FROM resources WHERE id = ?", (resource_id,)
    ).fetchone()
    if row is None:
        raise BookingError(404, "Resource not found.")
    return dict(row)


def _appointment(connection: sqlite3.Connection, appointment_id: int) -> dict:
    row = connection.execute(
        "SELECT id, resource_id, starts_at, ends_at, created_at, cancelled_at "
        "FROM appointments WHERE id = ?",
        (appointment_id,),
    ).fetchone()
    if row is None:
        raise BookingError(404, "Appointment not found.")
    return dict(row)


def _validate_slot(starts_at: datetime, now: datetime) -> None:
    if (
        starts_at.minute not in (0, 30)
        or starts_at.second != 0
        or starts_at.microsecond != 0
        or not OPENING_HOUR <= starts_at.hour < CLOSING_HOUR
    ):
        raise BookingError(
            422, "Use an aligned 30-minute slot within UTC opening hours."
        )
    if not now <= starts_at <= now + BOOKING_HORIZON:
        raise BookingError(422, "Appointment start must be within the booking horizon.")


class BookingService:
    def __init__(self, database: Database, *, clock: Callable[[], datetime] = utcnow):
        self.database = database
        self.clock = clock

    def _now(self) -> datetime:
        now = self.clock()
        if (
            not isinstance(now, datetime)
            or now.tzinfo is None
            or now.utcoffset() is None
        ):
            raise ValueError("Clock must return an aware datetime.")
        return now.astimezone(UTC)

    def create_resource(self, data: ResourceCreate) -> dict:
        created_at = self._now().isoformat()
        with self.database.connection(write=True) as connection:
            if connection.execute(
                "SELECT 1 FROM resources WHERE name = ?", (data.name,)
            ).fetchone():
                raise BookingError(409, "Resource name already exists.")
            inserted = connection.execute(
                "INSERT INTO resources (name, created_at) VALUES (?, ?)",
                (data.name, created_at),
            )
            return _resource(connection, inserted.lastrowid)

    def list_resources(self, query: Pagination) -> dict:
        with self.database.connection() as connection:
            total = connection.execute("SELECT count(*) FROM resources").fetchone()[0]
            rows = connection.execute(
                "SELECT id, name, created_at FROM resources "
                "ORDER BY id LIMIT ? OFFSET ?",
                (query.limit, query.offset),
            ).fetchall()
            return {
                "items": [dict(row) for row in rows],
                "total": total,
                "limit": query.limit,
                "offset": query.offset,
            }

    def availability(self, resource_id: int, day: date) -> dict:
        now = self._now()
        horizon = now + BOOKING_HORIZON
        if not now.date() <= day <= horizon.date():
            raise BookingError(
                422, "Availability date must be within the booking horizon."
            )
        midnight = datetime.combine(day, time(), tzinfo=UTC)
        with self.database.connection() as connection:
            _resource(connection, resource_id)
            rows = connection.execute(
                "SELECT starts_at FROM appointments WHERE resource_id = ? "
                "AND cancelled_at IS NULL AND starts_at >= ? AND starts_at < ?",
                (
                    resource_id,
                    midnight.isoformat(),
                    (midnight + timedelta(days=1)).isoformat(),
                ),
            ).fetchall()
            occupied = {row["starts_at"] for row in rows}
        items = []
        opening = midnight + timedelta(hours=OPENING_HOUR)
        for offset in range(16):
            starts_at = opening + offset * SLOT_LENGTH
            if now <= starts_at <= horizon:
                items.append(
                    {
                        "starts_at": starts_at,
                        "ends_at": starts_at + SLOT_LENGTH,
                        "available": starts_at.isoformat() not in occupied,
                    }
                )
        return {"resource_id": resource_id, "date": day, "items": items}

    def book(self, data: AppointmentCreate) -> dict:
        # The request model has already normalized the aware timestamp to UTC.
        starts_at = data.starts_at
        with self.database.connection(write=True) as connection:
            now = self._now()
            _validate_slot(starts_at, now)
            _resource(connection, data.resource_id)
            if connection.execute(
                "SELECT 1 FROM appointments WHERE resource_id = ? AND starts_at = ? "
                "AND cancelled_at IS NULL",
                (data.resource_id, starts_at.isoformat()),
            ).fetchone():
                raise BookingError(409, "Resource is already booked for that slot.")
            inserted = connection.execute(
                "INSERT INTO appointments "
                "(resource_id, starts_at, ends_at, created_at) "
                "VALUES (?, ?, ?, ?)",
                (
                    data.resource_id,
                    starts_at.isoformat(),
                    (starts_at + SLOT_LENGTH).isoformat(),
                    now.isoformat(),
                ),
            )
            return _appointment(connection, inserted.lastrowid)

    def get_appointment(self, appointment_id: int) -> dict:
        with self.database.connection() as connection:
            return _appointment(connection, appointment_id)

    def list_appointments(self, query: AppointmentQuery) -> dict:
        clauses = []
        parameters = []
        if query.resource_id is not None:
            clauses.append("resource_id = ?")
            parameters.append(query.resource_id)
        if query.active is not None:
            clauses.append(
                "cancelled_at IS NULL" if query.active else "cancelled_at IS NOT NULL"
            )
        where = " WHERE " + " AND ".join(clauses) if clauses else ""
        with self.database.connection() as connection:
            total = connection.execute(
                "SELECT count(*) FROM appointments" + where, parameters
            ).fetchone()[0]
            rows = connection.execute(
                "SELECT id, resource_id, starts_at, ends_at, created_at, cancelled_at "
                "FROM appointments" + where + " ORDER BY id LIMIT ? OFFSET ?",
                [*parameters, query.limit, query.offset],
            ).fetchall()
            return {
                "items": [dict(row) for row in rows],
                "total": total,
                "limit": query.limit,
                "offset": query.offset,
            }

    def cancel(self, appointment_id: int) -> dict:
        with self.database.connection(write=True) as connection:
            appointment = _appointment(connection, appointment_id)
            if appointment["cancelled_at"] is not None:
                return appointment
            now = self._now()
            if now < datetime.fromisoformat(appointment["created_at"]):
                raise ValueError("Clock cannot precede the appointment creation time.")
            connection.execute(
                "UPDATE appointments SET cancelled_at = ? WHERE id = ?",
                (now.isoformat(), appointment_id),
            )
            return _appointment(connection, appointment_id)
