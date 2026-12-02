"""Actual competing requests and rollback of booking/cancellation writes."""

import sqlite3
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from datetime import timedelta
from threading import Barrier


def test_competing_reservations_have_exactly_one_winner(
    client, app, resource, clock, monkeypatch
):
    original = app.state.database.connection
    all_ready = Barrier(2)

    @contextmanager
    def synchronized(*, write=False):
        if write:
            all_ready.wait(timeout=10)
        with original(write=write) as connection:
            yield connection

    monkeypatch.setattr(app.state.database, "connection", synchronized)
    payload = {
        "resource_id": resource["id"],
        "starts_at": (clock.value + timedelta(days=1)).isoformat(),
    }
    with ThreadPoolExecutor(max_workers=2) as pool:
        responses = list(
            pool.map(lambda _: client.post("/appointments", json=payload), range(2))
        )
    assert sorted(response.status_code for response in responses) == [201, 409]
    appointments = client.get("/appointments").json()
    assert appointments["total"] == 1
    assert appointments["items"][0]["cancelled_at"] is None


def test_late_failure_rolls_back_reservation_and_cancellation(
    client, app, resource, clock, monkeypatch
):
    start = clock.value + timedelta(days=1)
    booked = client.post(
        "/appointments",
        json={"resource_id": resource["id"], "starts_at": start.isoformat()},
    )
    assert booked.status_code == 201
    original = app.state.database.connection

    @contextmanager
    def fail_before_commit(*, write=False):
        with original(write=write) as connection:
            yield connection
            if write:
                raise sqlite3.OperationalError("synthetic-private-driver-detail")

    monkeypatch.setattr(app.state.database, "connection", fail_before_commit)
    results = [
        client.post(
            "/appointments",
            json={
                "resource_id": resource["id"],
                "starts_at": (start + timedelta(minutes=30)).isoformat(),
            },
        ),
        client.post(f"/appointments/{booked.json()['id']}/cancel"),
    ]
    for response in results:
        assert response.status_code == 503
        assert response.json()["error"]["code"] == "database_unavailable"
        assert "synthetic-private" not in response.text
    assert client.get("/appointments").json()["items"] == [booked.json()]
    slots = client.get(
        f"/resources/{resource['id']}/availability",
        params={"date": start.date().isoformat()},
    ).json()["items"]
    assert slots[0]["available"] is False and slots[1]["available"] is True
