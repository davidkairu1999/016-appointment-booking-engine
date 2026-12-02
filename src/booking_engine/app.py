"""Application factory for the local fixed-slot booking engine."""

from collections.abc import Callable
from datetime import datetime
from pathlib import Path as FilePath
from typing import Annotated

from fastapi import Depends, FastAPI, Path, Query

from .database import Database
from .http_support import error_response, install_handlers
from .models import (
    MAX_ID,
    Appointment,
    AppointmentCreate,
    AppointmentQuery,
    Availability,
    AvailabilityQuery,
    ErrorResponse,
    Health,
    NoQuery,
    Page,
    Pagination,
    Resource,
    ResourceCreate,
)
from .service import BookingError, BookingService, utcnow

RecordId = Annotated[int, Path(ge=1, le=MAX_ID)]


def no_query_parameters(query: Annotated[NoQuery, Query()]) -> None:
    """Validate that no unsupported query parameters were supplied."""


def create_app(
    database_path: str | FilePath,
    *,
    clock: Callable[[], datetime] = utcnow,
) -> FastAPI:
    database = Database(database_path)
    service = BookingService(database, clock=clock)
    app = FastAPI(
        title="Project 016 — Appointment Booking Engine",
        version="1.0.0",
        description="Fixed 30-minute UTC slots with a rolling 30-day booking horizon.",
        responses={
            status: {"model": ErrorResponse}
            for status in (404, 409, 413, 422, 500, 503)
        },
    )
    app.state.database = database
    app.state.service = service
    install_handlers(app)
    no_query = [Depends(no_query_parameters)]

    @app.exception_handler(BookingError)
    async def booking_error(request, error):
        return error_response(
            error.status_code,
            {404: "not_found", 409: "conflict", 422: "invalid_request"}[
                error.status_code
            ],
            error.message,
        )

    @app.get("/health", response_model=Health, dependencies=no_query)
    def health():
        with database.connection() as connection:
            connection.execute("SELECT 1")
        return {"status": "ok"}

    @app.post(
        "/resources", response_model=Resource, status_code=201, dependencies=no_query
    )
    def create_resource(data: ResourceCreate):
        return service.create_resource(data)

    @app.get("/resources", response_model=Page[Resource])
    def list_resources(query: Annotated[Pagination, Query()]):
        return service.list_resources(query)

    @app.get("/resources/{resource_id}/availability", response_model=Availability)
    def availability(
        resource_id: RecordId, query: Annotated[AvailabilityQuery, Query()]
    ):
        return service.availability(resource_id, query.date)

    @app.post(
        "/appointments",
        response_model=Appointment,
        status_code=201,
        dependencies=no_query,
    )
    def book(data: AppointmentCreate):
        return service.book(data)

    @app.get("/appointments", response_model=Page[Appointment])
    def list_appointments(query: Annotated[AppointmentQuery, Query()]):
        return service.list_appointments(query)

    @app.get(
        "/appointments/{appointment_id}",
        response_model=Appointment,
        dependencies=no_query,
    )
    def get_appointment(appointment_id: RecordId):
        return service.get_appointment(appointment_id)

    @app.post(
        "/appointments/{appointment_id}/cancel",
        response_model=Appointment,
        dependencies=no_query,
    )
    def cancel(appointment_id: RecordId):
        return service.cancel(appointment_id)

    return app
