"""Bounded resource, appointment and availability contracts."""

import re
from datetime import UTC, datetime
from datetime import date as CalendarDate
from typing import Annotated, Literal

from pydantic import (
    AfterValidator,
    AwareDatetime,
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    StrictInt,
)

MAX_ID = 2**63 - 1


def clean_name(value):
    if not isinstance(value, str) or not value.isprintable():
        raise ValueError("Resource names must contain printable characters.")
    return value.strip()


def iso_timestamp(value):
    if (
        not isinstance(value, str)
        or len(value) > 40
        or re.match(r"^\d{4}-\d{2}-\d{2}T", value) is None
    ):
        raise ValueError("Use an aware ISO date-time string.")
    return value


def iso_date(value):
    if not isinstance(value, str) or re.fullmatch(r"\d{4}-\d{2}-\d{2}", value) is None:
        raise ValueError("Use a date in YYYY-MM-DD format.")
    return value


def to_utc(value: datetime) -> datetime:
    try:
        return value.astimezone(UTC)
    except (ValueError, OverflowError):
        raise ValueError("Timestamp cannot be represented in UTC.") from None


Name = Annotated[str, BeforeValidator(clean_name), Field(min_length=1, max_length=100)]
Identifier = Annotated[StrictInt, Field(ge=1, le=MAX_ID)]
UTCDateTime = Annotated[AwareDatetime, AfterValidator(to_utc)]


class APIModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class NoQuery(APIModel):
    """Single-resource and mutation routes do not accept query parameters."""


class Pagination(APIModel):
    limit: Annotated[int, Field(ge=1, le=100)] = 20
    offset: Annotated[int, Field(ge=0, le=10000)] = 0


class AppointmentQuery(Pagination):
    resource_id: Annotated[int | None, Field(ge=1, le=MAX_ID)] = None
    active: bool | None = None


class AvailabilityQuery(APIModel):
    date: Annotated[CalendarDate, BeforeValidator(iso_date)]


class ResourceCreate(APIModel):
    name: Name


class Resource(APIModel):
    id: Identifier
    name: Name
    created_at: UTCDateTime


class AppointmentCreate(APIModel):
    resource_id: Identifier
    starts_at: Annotated[UTCDateTime, BeforeValidator(iso_timestamp)]


class Appointment(APIModel):
    id: Identifier
    resource_id: Identifier
    starts_at: UTCDateTime
    ends_at: UTCDateTime
    created_at: UTCDateTime
    cancelled_at: UTCDateTime | None


class Slot(APIModel):
    starts_at: UTCDateTime
    ends_at: UTCDateTime
    available: bool


class Availability(APIModel):
    resource_id: Identifier
    date: CalendarDate
    items: Annotated[list[Slot], Field(max_length=16)]


class Page[Item](APIModel):
    items: list[Item]
    total: Annotated[StrictInt, Field(ge=0)]
    limit: Annotated[StrictInt, Field(ge=1, le=100)]
    offset: Annotated[StrictInt, Field(ge=0, le=10000)]


class Health(APIModel):
    status: Literal["ok"]


class ErrorDetail(APIModel):
    code: str
    message: str


class ErrorResponse(APIModel):
    error: ErrorDetail
