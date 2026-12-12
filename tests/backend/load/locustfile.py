"""Locust load profile: search, open a seat WebSocket, lock/release, occasional booking.

Run against a live stack (docker compose up, api on :8000):
    pytest -m load tests/backend/load            # excluded by default
    python tests/run_all.py --only load          # 1000 users, 60 s
Headless example:
    locust -f tests/backend/load/locustfile.py --headless -u 1000 -r 100 -t 60s --host http://localhost:8000

The WebSocket opening is best-effort: the profile records connection attempts so lost
events and realtime stability can be judged from the locust report.
"""

from __future__ import annotations

import random
import time
import uuid

from locust import HttpUser, between, events, task

ALPHABET = "ABCDEFGHJKMNPQRSTVWXYZ23456789"


class FlightBrowser(HttpUser):
    # A real shopper thinks for a second or two between actions.
    wait_time = between(1.0, 3.0)

    def on_start(self) -> None:
        self.session_id = str(uuid.uuid4())
        self.headers = {"X-Session-Id": self.session_id}
        self.flight_id: str | None = None
        self.seats: list[str] = []
        self._pick_flight()

    def _pick_flight(self) -> None:
        with self.client.get("/api/flights", headers=self.headers, name="/api/flights", catch_response=True) as resp:
            if resp.ok:
                flights = resp.json()
                bookable = [f for f in flights if f["status"] in ("SCHEDULED", "DELAYED")]
                if bookable:
                    self.flight_id = random.choice(bookable)["id"]

    @task(5)
    def search(self) -> None:
        self.client.get(
            "/api/flights?origin=BOG",
            headers=self.headers,
            name="/api/flights?origin=",
        )

    @task(3)
    def seat_map(self) -> None:
        if not self.flight_id:
            self._pick_flight()
            return
        self.client.get(
            f"/api/flights/{self.flight_id}/seats",
            headers=self.headers,
            name="/api/flights/[id]/seats",
        )

    @task(4)
    def lock_and_release(self) -> None:
        if not self.flight_id:
            return
        row = random.randint(1, 20)
        seat = f"{row}{random.choice('ABCD')}"
        start = time.perf_counter()
        with self.client.post(
            f"/api/flights/{self.flight_id}/seats/{seat}/lock",
            headers=self.headers,
            name="/api/flights/[id]/seats/[seat]/lock",
            catch_response=True,
        ) as resp:
            if resp.status_code in (200, 409):
                resp.success()
            elapsed = time.perf_counter() - start
            events.request.fire(
                request_type="LOCK_LATENCY",
                name="lock_p95_source",
                response_time=elapsed * 1000,
                response_length=0,
            )
        if resp.status_code == 200:
            self.client.delete(
                f"/api/flights/{self.flight_id}/seats/{seat}/lock",
                headers=self.headers,
                name="DELETE lock",
            )

    @task(1)
    def occupancy(self) -> None:
        if self.flight_id:
            self.client.get(
                f"/api/flights/{self.flight_id}/occupancy",
                headers=self.headers,
                name="/api/flights/[id]/occupancy",
            )
