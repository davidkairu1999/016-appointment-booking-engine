"""UTC slots, bounded availability and retained cancellation history."""

from datetime import UTC, datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from booking_engine.app import create_app


def book(client, resource_id, starts_at):
    value = starts_at.isoformat() if isinstance(starts_at, datetime) else starts_at
    return client.post(
        "/appointments", json={"resource_id": resource_id, "starts_at": value}
    )


def assert_error(response, status, code):
    assert response.status_code == status
    body = response.json()
    assert set(body) == {"error"}
    assert set(body["error"]) == {"code", "message"}
    assert body["error"]["code"] == code
    assert body["error"]["message"]


def test_health_docs_resource_normalization_uniqueness_and_pagination(client, clock):
    assert client.get("/health").json() == {"status": "ok"}
    assert client.get("/docs").status_code == 200
    assert (
        "/appointments/{appointment_id}/cancel"
        in client.get("/openapi.json").json()["paths"]
    )
    created = client.post("/resources", json={"name": "  Fictional room  "})
    assert created.status_code == 201
    resource = created.json()
    assert set(resource) == {"id", "name", "created_at"}
    assert resource["name"] == "Fictional room"
    assert datetime.fromisoformat(resource["created_at"]) == clock.value
    duplicate = client.post("/resources", json={"name": "Fictional room"})
    assert_error(duplicate, 409, "conflict")
    other = client.post("/resources", json={"name": "fictional room"})
    assert other.status_code == 201
    page = client.get("/resources", params={"limit": 1, "offset": 1}).json()
    assert page == {"items": [other.json()], "total": 2, "limit": 1, "offset": 1}


@pytest.mark.parametrize(
    "data",
    [
        {},
        {"name": None},
        {"name": " "},
        {"name": "x" * 101},
        {"name": "first\nsecond"},
        {"name": "Fictional", "capacity": 2},
    ],
)
def test_invalid_resource_inputs_are_rejected(client, data):
    assert_error(client.post("/resources", json=data), 422, "invalid_request")
    assert client.get("/resources").json()["total"] == 0


def test_utc_conversion_adjacent_slots_and_independent_resources(
    client, resource, clock
):
    response = book(client, resource["id"], "2026-12-02T12:00:00+03:00")
    assert response.status_code == 201
    appointment = response.json()
    assert set(appointment) == {
        "id",
        "resource_id",
        "starts_at",
        "ends_at",
        "created_at",
        "cancelled_at",
    }
    start = datetime.fromisoformat(appointment["starts_at"])
    end = datetime.fromisoformat(appointment["ends_at"])
    assert start == clock.value and start.utcoffset() == timedelta(0)
    assert end - start == timedelta(minutes=30)
    assert datetime.fromisoformat(appointment["created_at"]) == clock.value
    assert appointment["cancelled_at"] is None
    assert client.get(f"/appointments/{appointment['id']}").json() == appointment
    assert_error(book(client, resource["id"], clock.value), 409, "conflict")
    assert (
        book(client, resource["id"], clock.value + timedelta(minutes=30)).status_code
        == 201
    )
    other = client.post("/resources", json={"name": "Fictional second room"}).json()
    assert book(client, other["id"], clock.value).status_code == 201


@pytest.mark.parametrize(
    "case",
    [
        "past",
        "before-open",
        "at-close",
        "unaligned-minute",
        "seconds",
        "microseconds",
        "beyond-horizon",
        "naive",
        "number",
        "null",
    ],
)
def test_invalid_booking_boundaries_leave_no_appointment(client, resource, clock, case):
    values = {
        "past": clock.value - timedelta(days=1),
        "before-open": clock.value + timedelta(days=1, minutes=-30),
        "at-close": clock.value + timedelta(hours=8),
        "unaligned-minute": clock.value + timedelta(minutes=1),
        "seconds": clock.value + timedelta(seconds=1),
        "microseconds": clock.value + timedelta(microseconds=1),
        "beyond-horizon": clock.value + timedelta(days=30, minutes=30),
        "naive": "2026-12-02T09:00:00",
        "number": 1796202000,
        "null": None,
    }
    assert_error(book(client, resource["id"], values[case]), 422, "invalid_request")
    assert client.get("/appointments").json()["total"] == 0


def test_exact_now_last_operating_slot_and_horizon_start_are_inclusive(
    client, resource, clock
):
    for start in (
        clock.value,
        clock.value + timedelta(hours=7, minutes=30),
        clock.value + timedelta(days=30),
    ):
        response = book(client, resource["id"], start)
        assert response.status_code == 201
        assert datetime.fromisoformat(response.json()["starts_at"]) == start
    assert client.get("/appointments").json()["total"] == 3


def test_timezone_aware_clock_uses_same_utc_operating_window(client, resource, clock):
    clock.value = datetime(2026, 12, 2, 12, tzinfo=timezone(timedelta(hours=3)))
    response = book(client, resource["id"], "2026-12-02T04:00:00-05:00")
    assert response.status_code == 201
    assert datetime.fromisoformat(response.json()["starts_at"]) == datetime(
        2026, 12, 2, 9, tzinfo=UTC
    )


def test_availability_reports_eligible_slots_and_marks_occupied(
    client, resource, clock
):
    date = (clock.value + timedelta(days=1)).date().isoformat()
    endpoint = f"/resources/{resource['id']}/availability"
    response = client.get(endpoint, params={"date": date})
    assert response.status_code == 200
    body = response.json()
    assert set(body) == {"resource_id", "date", "items"}
    assert body["resource_id"] == resource["id"] and body["date"] == date
    slots = body["items"]
    assert len(slots) == 16
    assert all(set(slot) == {"starts_at", "ends_at", "available"} for slot in slots)
    assert all(slot["available"] is True for slot in slots)
    starts = [datetime.fromisoformat(slot["starts_at"]) for slot in slots]
    assert starts == [
        clock.value + timedelta(days=1, minutes=30 * index) for index in range(16)
    ]
    assert all(
        datetime.fromisoformat(slot["ends_at"]) - start == timedelta(minutes=30)
        for slot, start in zip(slots, starts, strict=True)
    )
    assert book(client, resource["id"], starts[4]).status_code == 201
    occupied = client.get(endpoint, params={"date": date}).json()["items"]
    assert [slot["available"] for slot in occupied] == [
        index != 4 for index in range(16)
    ]


def test_availability_clips_today_and_horizon_and_can_be_empty(client, resource, clock):
    endpoint = f"/resources/{resource['id']}/availability"
    clock.value += timedelta(minutes=15)
    today = client.get(
        endpoint, params={"date": clock.value.date().isoformat()}
    ).json()["items"]
    assert len(today) == 15
    assert datetime.fromisoformat(today[0]["starts_at"]).hour == 9
    assert datetime.fromisoformat(today[0]["starts_at"]).minute == 30
    horizon = (clock.value + timedelta(days=30)).date().isoformat()
    boundary = client.get(endpoint, params={"date": horizon}).json()["items"]
    assert len(boundary) == 1
    assert datetime.fromisoformat(boundary[0]["starts_at"]).hour == 9
    clock.value = clock.value.replace(hour=17, minute=0)
    assert (
        client.get(endpoint, params={"date": clock.value.date().isoformat()}).json()[
            "items"
        ]
        == []
    )
    for day in (
        clock.value.date() - timedelta(days=1),
        clock.value.date() + timedelta(days=31),
    ):
        assert_error(
            client.get(endpoint, params={"date": day.isoformat()}),
            422,
            "invalid_request",
        )
    assert_error(client.get(endpoint), 422, "invalid_request")


def test_cancellation_is_idempotent_restores_availability_and_allows_new_booking(
    client, resource, clock
):
    start = clock.value + timedelta(days=1)
    appointment = book(client, resource["id"], start).json()
    endpoint = f"/appointments/{appointment['id']}/cancel"
    clock.value += timedelta(minutes=10)
    cancelled = client.post(endpoint)
    assert cancelled.status_code == 200
    first = cancelled.json()
    assert datetime.fromisoformat(first["cancelled_at"]) == clock.value
    clock.value += timedelta(minutes=10)
    assert client.post(endpoint).json() == first
    slots = client.get(
        f"/resources/{resource['id']}/availability",
        params={"date": start.date().isoformat()},
    ).json()["items"]
    assert slots[0]["available"] is True
    rebooked = book(client, resource["id"], start)
    assert rebooked.status_code == 201
    assert rebooked.json()["id"] != appointment["id"]
    assert client.get(f"/appointments/{appointment['id']}").json() == first
    clock.value = start + timedelta(days=1)
    assert (
        client.post(f"/appointments/{rebooked.json()['id']}/cancel").status_code == 200
    )


def test_appointment_filters_pagination_and_persistence(
    client, resource, clock, db_path
):
    other = client.post("/resources", json={"name": "Fictional other resource"}).json()
    first = book(client, resource["id"], clock.value + timedelta(days=1)).json()
    second = book(
        client, resource["id"], clock.value + timedelta(days=1, minutes=30)
    ).json()
    third = book(client, other["id"], clock.value + timedelta(days=1)).json()
    cancelled = client.post(f"/appointments/{first['id']}/cancel").json()
    all_items = [cancelled, second, third]
    assert client.get("/appointments").json()["items"] == all_items
    page = client.get("/appointments", params={"limit": 1, "offset": 1}).json()
    assert page == {"items": [second], "total": 3, "limit": 1, "offset": 1}
    active = client.get(
        "/appointments", params={"resource_id": resource["id"], "active": "true"}
    ).json()
    assert active["items"] == [second] and active["total"] == 1
    inactive = client.get("/appointments", params={"active": "false"}).json()
    assert inactive["items"] == [cancelled] and inactive["total"] == 1
    assert client.get("/appointments", params={"offset": 3}).json()["items"] == []
    with TestClient(create_app(db_path, clock=clock)) as reopened:
        assert reopened.get("/appointments").json()["items"] == all_items
        assert reopened.get("/resources").json()["items"] == [resource, other]


def test_missing_resources_invalid_ids_and_unsupported_inputs(client, resource, clock):
    assert_error(book(client, 99999, clock.value), 404, "not_found")
    assert_error(book(client, True, clock.value), 422, "invalid_request")
    assert_error(client.get("/appointments/99999"), 404, "not_found")
    assert_error(client.post("/appointments/99999/cancel"), 404, "not_found")
    assert_error(
        client.get(
            "/resources/99999/availability",
            params={"date": clock.value.date().isoformat()},
        ),
        404,
        "not_found",
    )
    assert_error(client.get("/appointments/0"), 422, "invalid_request")
    for endpoint in ("/resources", "/appointments"):
        for params in (
            {"limit": 0},
            {"limit": 101},
            {"offset": -1},
            {"offset": 10001},
            {"unexpected": "value"},
        ):
            assert_error(client.get(endpoint, params=params), 422, "invalid_request")
    assert_error(
        client.get("/appointments", params={"active": "perhaps"}),
        422,
        "invalid_request",
    )
    assert_error(
        client.post(
            "/appointments",
            json={
                "resource_id": resource["id"],
                "starts_at": clock.value.isoformat(),
                "ends_at": (clock.value + timedelta(hours=1)).isoformat(),
            },
        ),
        422,
        "invalid_request",
    )
