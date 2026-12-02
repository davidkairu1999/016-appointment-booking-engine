"""Explicit storage and loopback-only launcher configuration."""

import sys

import pytest

from booking_engine import cli
from booking_engine.database import Database


def test_launcher_initializes_owned_storage_and_uses_loopback(monkeypatch, tmp_path):
    path = tmp_path / "synthetic-bookings.sqlite3"
    monkeypatch.setattr(
        sys, "argv", ["booking-engine", "init-db", "--database", str(path)]
    )
    assert cli.main() == 0
    with Database(path).connection() as connection:
        assert (
            connection.execute("SELECT COUNT(*) FROM appointments").fetchone()[0] == 0
        )
    captured = {}
    monkeypatch.setattr(
        cli.uvicorn, "run", lambda app, **options: captured.update(options)
    )
    monkeypatch.setattr(
        sys, "argv", ["booking-engine", "serve", "--database", str(path)]
    )
    assert cli.main() == 0
    assert captured["host"] == "127.0.0.1" and captured["port"] == 8016
    assert captured["access_log"] is False


def test_version_and_missing_database_error_are_safe(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(sys, "argv", ["booking-engine", "--version"])
    with pytest.raises(SystemExit) as stopped:
        cli.main()
    assert stopped.value.code == 0
    assert capsys.readouterr().out.strip() == "booking-engine 1.0.0"
    path = tmp_path / "synthetic-private-missing.sqlite3"
    monkeypatch.setattr(
        sys, "argv", ["booking-engine", "serve", "--database", str(path)]
    )
    with pytest.raises(SystemExit) as stopped:
        cli.main()
    assert stopped.value.code == 2
    assert str(path) not in capsys.readouterr().err
    assert not path.exists()
