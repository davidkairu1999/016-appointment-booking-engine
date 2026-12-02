"""Exercise an installed service over owned loopback HTTP using synthetic data."""

import argparse
import json
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from datetime import UTC, datetime, timedelta
from pathlib import Path


def demonstrate(python: Path, output: Path) -> None:
    root = Path(__file__).resolve().parents[1]
    qa = root / ".qa"
    qa.mkdir(exist_ok=True)
    lines = [
        "PROJECT 016 — ACTUAL INSTALLED SYNTHETIC HTTP DEMONSTRATION",
        "Loopback only. UTC timestamps are actual observations, not benchmarks.",
        "",
    ]
    with tempfile.TemporaryDirectory(prefix="smoke-", dir=qa) as temporary:
        database = Path(temporary) / "bookings.sqlite3"
        subprocess.run(
            [
                str(python),
                "-I",
                "-m",
                "booking_engine",
                "init-db",
                "--database",
                str(database),
            ],
            cwd=root.parent,
            check=True,
            capture_output=True,
        )
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            port = probe.getsockname()[1]
        process = subprocess.Popen(
            [
                str(python),
                "-I",
                "-m",
                "booking_engine",
                "serve",
                "--database",
                str(database),
                "--port",
                str(port),
            ],
            cwd=root.parent,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
        )
        base = f"http://127.0.0.1:{port}"
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

        def request(method, path, expected, payload=None, record=True):
            data = json.dumps(payload).encode() if payload is not None else None
            req = urllib.request.Request(
                base + path,
                data=data,
                method=method,
                headers={"Content-Type": "application/json"},
            )
            try:
                response = opener.open(req, timeout=2)
            except urllib.error.HTTPError as error:
                response = error
            with response:
                status, body = response.status, response.read(65536)
            assert status == expected, (method, path, status)
            result = json.loads(body) if body else None
            if record:
                lines.extend(
                    [
                        f"{method} {path}"
                        + (" " + json.dumps(payload) if payload is not None else ""),
                        f"HTTP {status}",
                        json.dumps(result, ensure_ascii=False, sort_keys=True)
                        if result is not None
                        else "(empty body)",
                        "",
                    ]
                )
            return result

        try:
            deadline = time.monotonic() + 10
            while True:
                if process.poll() is not None:
                    raise RuntimeError("Synthetic server exited before readiness.")
                try:
                    request("GET", "/health", 200, record=False)
                    break
                except (urllib.error.URLError, TimeoutError):
                    if time.monotonic() >= deadline:
                        raise RuntimeError(
                            "Synthetic server did not become ready."
                        ) from None
                    time.sleep(0.03)
            assert request("GET", "/health", 200) == {"status": "ok"}
            date = (datetime.now(UTC).date() + timedelta(days=1)).isoformat()
            resource = request("POST", "/resources", 201, {"name": "Demo room"})
            resource_id = resource["id"]
            slot = f"{date}T12:00:00+03:00"
            availability_path = f"/resources/{resource_id}/availability?date={date}"
            initial = request("GET", availability_path, 200, record=False)
            assert len(initial["items"]) == 16 and all(
                row["available"] for row in initial["items"]
            )
            payload = {"resource_id": resource_id, "starts_at": slot}
            appointment = request("POST", "/appointments", 201, payload)
            appointment_id = appointment["id"]
            assert appointment["starts_at"] == f"{date}T09:00:00Z"
            assert appointment["ends_at"] == f"{date}T09:30:00Z"
            request("POST", "/appointments", 409, payload)
            occupied = request("GET", availability_path, 200, record=False)
            assert not occupied["items"][0]["available"]
            cancelled = request("POST", f"/appointments/{appointment_id}/cancel", 200)
            repeated = request("POST", f"/appointments/{appointment_id}/cancel", 200)
            assert cancelled["cancelled_at"] is not None and repeated == cancelled
            released = request("GET", availability_path, 200, record=False)
            assert released["items"][0]["available"]
            rebooked = request("POST", "/appointments", 201, payload)
            assert rebooked["id"] != appointment_id
            active = request(
                "GET",
                f"/appointments?resource_id={resource_id}&active=true&limit=1",
                200,
            )
            assert active["total"] == 1 and active["items"][0]["id"] == rebooked["id"]
            request(
                "POST",
                "/appointments",
                422,
                {"resource_id": resource_id, "starts_at": f"{date}T17:00:00Z"},
            )
            request(
                "POST",
                "/appointments",
                422,
                {"resource_id": resource_id, "starts_at": f"{date}T09:15:00Z"},
            )
            request("GET", "/appointments/99999", 404)
            assert (
                request("GET", f"/appointments/{appointment_id}", 200, record=False)
                == cancelled
            )
            assert request("GET", "/resources?limit=1", 200, record=False)["total"] == 1
            request("GET", availability_path, 200)
            request("GET", "/openapi.json", 200, record=False)
        finally:
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=5)
            if process.stderr:
                process.stderr.close()
    output.parent.mkdir(exist_ok=True)
    output.write_text("\n".join(lines), encoding="utf-8")
    print(
        "PASS: installed loopback UTC booking, conflicts, cancellation, rebooking, "
        "availability, filtering and invalid-slot outcomes"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--python", type=Path, default=Path(sys.executable))
    parser.add_argument("--output", type=Path, default=Path(".qa/demo.txt"))
    args = parser.parse_args()
    demonstrate(args.python.absolute(), args.output.absolute())
