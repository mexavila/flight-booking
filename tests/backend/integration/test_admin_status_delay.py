"""P7.2 — status + delay over REST, and the public list WS receives `flight.updated`."""

from __future__ import annotations

import asyncio
import json
import time
from collections.abc import AsyncIterator
from typing import Any

from datetime import UTC, datetime, timedelta

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.testclient import TestClient

from app.api.ws import WsManager
from app.infrastructure.redis_broker import RedisEventBroker, flights_channel

ADMIN = {"X-Admin-Token": "admin-dev-token"}


async def _flight_id(api_client: AsyncClient, db_session: AsyncSession) -> str:
    from app.infrastructure.seed import seed_flights

    await seed_flights(db_session)
    flights = (await api_client.get("/api/flights")).json()
    return next(f["id"] for f in flights if not f["id"].startswith("DEMO-"))


async def test_delay_persists_and_is_returned(
    api_client: AsyncClient, db_session: AsyncSession
) -> None:
    fid = await _flight_id(api_client, db_session)
    response = await api_client.patch(
        f"/api/admin/flights/{fid}/status",
        json={"status": "DELAYED", "delay_minutes": 45},
        headers=ADMIN,
    )
    assert response.status_code == 200
    assert response.json()["delay_minutes"] == 45
    detail = (await api_client.get(f"/api/flights/{fid}")).json()
    assert detail["status"] == "DELAYED"
    assert detail["delay_minutes"] == 45


async def test_delayed_without_minutes_is_422(
    api_client: AsyncClient, db_session: AsyncSession
) -> None:
    fid = await _flight_id(api_client, db_session)
    response = await api_client.patch(
        f"/api/admin/flights/{fid}/status", json={"status": "DELAYED"}, headers=ADMIN
    )
    assert response.status_code == 422
    assert response.json()["code"] == "VALIDATION_ERROR"


async def test_back_to_scheduled_clears_delay(
    api_client: AsyncClient, db_session: AsyncSession
) -> None:
    fid = await _flight_id(api_client, db_session)
    await api_client.patch(
        f"/api/admin/flights/{fid}/status",
        json={"status": "DELAYED", "delay_minutes": 20},
        headers=ADMIN,
    )
    response = await api_client.patch(
        f"/api/admin/flights/{fid}/status", json={"status": "SCHEDULED"}, headers=ADMIN
    )
    assert response.status_code == 200
    assert response.json()["delay_minutes"] == 0


@pytest.mark.parametrize("status", ["SCHEDULED", "DELAYED", "CANCELLED", "SOLD_OUT"])
async def test_each_status_is_accepted(
    api_client: AsyncClient, db_session: AsyncSession, status: str
) -> None:
    fid = await _flight_id(api_client, db_session)
    body = {"status": status}
    if status == "DELAYED":
        body["delay_minutes"] = 15
    response = await api_client.patch(
        f"/api/admin/flights/{fid}/status", json=body, headers=ADMIN
    )
    assert response.status_code == 200
    assert response.json()["status"] == status


@pytest.mark.parametrize("status", ["SCHEDULED", "DELAYED", "CANCELLED", "SOLD_OUT"])
async def test_departed_flight_rejects_status_changes(
    api_client: AsyncClient, db_session: AsyncSession, status: str
) -> None:
    fid = await _flight_id(api_client, db_session)
    departed = await api_client.patch(
        f"/api/admin/flights/{fid}/status",
        json={"status": "DEPARTED"},
        headers=ADMIN,
    )
    assert departed.status_code == 200

    response = await api_client.patch(
        f"/api/admin/flights/{fid}/status",
        json={"status": status, "delay_minutes": 15 if status == "DELAYED" else 0},
        headers=ADMIN,
    )

    assert response.status_code == 409
    assert response.json()["code"] == "FLIGHT_DEPARTED"


async def test_reschedule_reactivates_departed_flight_and_publishes_update(
    api_client: AsyncClient,
    db_session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from app.infrastructure.redis_broker import RedisEventBroker

    fid = await _flight_id(api_client, db_session)
    await api_client.patch(
        f"/api/admin/flights/{fid}/status",
        json={"status": "DEPARTED"},
        headers=ADMIN,
    )
    global_events: list[tuple[str, dict[str, object]]] = []
    flight_events: list[tuple[str, str, dict[str, object]]] = []

    async def publish_global(
        _broker: RedisEventBroker, event_type: str, payload: dict[str, object]
    ) -> None:
        global_events.append((event_type, payload))

    async def publish(
        _broker: RedisEventBroker,
        flight_id: str,
        event_type: str,
        payload: dict[str, object],
    ) -> dict[str, object]:
        flight_events.append((flight_id, event_type, payload))
        return {}

    monkeypatch.setattr(RedisEventBroker, "publish_global", publish_global)
    monkeypatch.setattr(RedisEventBroker, "publish", publish)
    before = datetime.now(UTC)

    response = await api_client.post(
        f"/api/admin/flights/{fid}/reschedule",
        json={"minutes_from_now": 5},
        headers=ADMIN,
    )

    after = datetime.now(UTC)
    assert response.status_code == 200
    flight = response.json()
    assert flight["status"] == "SCHEDULED"
    assert flight["delay_minutes"] == 0
    departure = datetime.fromisoformat(flight["departure_at"])
    assert before + timedelta(minutes=5) <= departure <= after + timedelta(minutes=5)
    assert len(global_events) == len(flight_events) == 1
    assert global_events[0][0] == flight_events[0][1] == "flight.updated"
    assert flight_events[0][0] == fid
    assert global_events[0][1]["status"] == "SCHEDULED"
    event_departure = datetime.fromisoformat(str(global_events[0][1]["departure_at"]))
    assert event_departure == departure


@pytest.mark.parametrize("minutes", [0, 1441])
async def test_reschedule_rejects_minutes_out_of_range(
    api_client: AsyncClient, db_session: AsyncSession, minutes: int
) -> None:
    fid = await _flight_id(api_client, db_session)
    response = await api_client.post(
        f"/api/admin/flights/{fid}/reschedule",
        json={"minutes_from_now": minutes},
        headers=ADMIN,
    )
    assert response.status_code == 422


# --- WebSocket: a client on /ws/flights sees the change -------------------------------


class FakePubSub:
    def __init__(self, broker: Broker) -> None:
        self._broker = broker
        self._queue: asyncio.Queue[str] = asyncio.Queue()
        self.channel: str | None = None
        broker.clients.add(self)

    async def subscribe(self, channel: str) -> None:
        self.channel = channel

    async def listen(self) -> AsyncIterator[dict[str, Any]]:
        while True:
            yield {"type": "message", "data": await self._queue.get()}

    async def unsubscribe(self, _channel: str) -> None:
        return None

    async def aclose(self) -> None:
        self._broker.clients.discard(self)


class Broker:
    def __init__(self) -> None:
        self.clients: set[FakePubSub] = set()
        self.loop: asyncio.AbstractEventLoop | None = None

    def factory(self) -> FakePubSub:
        self.loop = asyncio.get_event_loop()
        return FakePubSub(self)

    def wait_subscribed(self, channel: str, timeout: float = 5.0) -> None:
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if any(c.channel == channel for c in self.clients):
                return
            time.sleep(0.01)
        raise AssertionError(f"no subscriber on {channel}")

    def publish(self, channel: str, data: str) -> None:
        assert self.loop is not None
        for client in list(self.clients):
            if client.channel == channel:
                self.loop.call_soon_threadsafe(client._queue.put_nowait, data)


class FakeRedis:
    def __init__(self, broker: Broker) -> None:
        self._broker = broker
        self._seq = 0

    async def incr(self, _key: str) -> int:
        self._seq += 1
        return self._seq

    async def get(self, _key: str) -> None:
        return None

    async def publish(self, channel: str, data: str) -> None:
        self._broker.publish(channel, data)


def test_ws_flights_receives_flight_updated_with_delay() -> None:
    from datetime import UTC, datetime

    from app import main as main_module
    from app.application.update_flight_status import UpdateFlightStatus
    from app.domain.flights import Flight, FlightStatus

    broker = Broker()
    manager = WsManager(redis=None, pubsub_factory=broker.factory)  # type: ignore[arg-type]
    app = main_module.create_app()

    class Repo:
        async def get(self, _i: str) -> Flight:
            return base

        async def update_status(self, _i: str, status: FlightStatus) -> Flight:
            return base.with_status(status, 0)

        async def set_status_and_delay(
            self, _i: str, status: FlightStatus, delay: int
        ) -> Flight:
            return base.with_status(status, delay)

    base = Flight(
        id="f1",
        origin="BOG",
        destination="MDE",
        departure_at=datetime(2026, 1, 3, 6, 0, tzinfo=UTC),
        price=189000,
        status=FlightStatus.SCHEDULED,
        seat_rows=30,
        seat_cols="ABCDEF",
    )
    use_case = UpdateFlightStatus(Repo(), RedisEventBroker(FakeRedis(broker)))  # type: ignore[arg-type]

    with TestClient(app) as client:
        app.state.ws_manager = manager
        with client.websocket_connect("/ws/flights") as ws:
            assert ws.receive_json()["type"] == "connected"
            broker.wait_subscribed(flights_channel())
            run = asyncio.run_coroutine_threadsafe(
                use_case.execute("f1", FlightStatus.DELAYED, delay_minutes=45),
                broker.loop,  # type: ignore[arg-type]
            )
            run.result(timeout=5)
            message = ws.receive_json()
            assert message["type"] == "flight.updated"
            assert message["payload"]["status"] == "DELAYED"
            assert message["payload"]["delay_minutes"] == 45
            assert message["payload"]["departure_at"].startswith("2026-01-03T06:45")
            assert json.dumps(message)
