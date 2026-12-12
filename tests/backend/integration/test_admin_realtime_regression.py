"""P7.10 — real-time regression: admin actions reach OTHER clients with no reload.

A public list client (WS /ws/flights) and a seat-map client (WS /ws/flights/{id}) must see
every admin change. These tests drive the real use cases through the broker and assert
what a second, independent client receives.
"""

from __future__ import annotations

import asyncio
import json
import time
from collections.abc import AsyncIterator
from datetime import UTC, datetime
from typing import Any

import pytest
from starlette.testclient import TestClient

from app.api.ws import WsManager
from app.domain.flights import FlightStatus
from app.infrastructure.redis_broker import RedisEventBroker, flight_channel, flights_channel

FLIGHT = "f1"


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

    async def get(self, _key: str) -> str | None:
        return str(self._seq) if self._seq else None

    async def publish(self, channel: str, data: str) -> None:
        self._broker.publish(channel, data)


SNAPSHOT = {
    "seats": [
        {"seat": "1A", "state": "AVAILABLE", "locked_until": None, "mine": False},
        {"seat": "1B", "state": "AVAILABLE", "locked_until": None, "mine": False},
    ],
    "occupancy": {"available": 2, "locked": 0, "booked": 0, "total": 2},
    "seq": 0,
}


@pytest.fixture
def wired(no_background_lifespan):
    from app import main as main_module

    broker = Broker()
    manager = WsManager(redis=None, pubsub_factory=broker.factory)  # type: ignore[arg-type]
    fake_redis = FakeRedis(broker)

    async def snapshot_builder(_fid: str, _sid: str) -> dict:
        return SNAPSHOT

    app = main_module.create_app()
    app.router.lifespan_context = no_background_lifespan
    app.state.ws_manager = manager
    app.state.redis = fake_redis
    app.state.seat_snapshot_builder = snapshot_builder
    yield app, broker, manager, fake_redis


def _run(coro: Any, broker: Broker) -> Any:
    return asyncio.run_coroutine_threadsafe(coro, broker.loop).result(timeout=5)  # type: ignore[arg-type]


@pytest.mark.parametrize("status", [FlightStatus.DELAYED, FlightStatus.DEPARTED])
def test_list_client_sees_status_change(wired, status: FlightStatus) -> None:
    from app.application.update_flight_status import UpdateFlightStatus
    from app.domain.flights import Flight

    app, broker, manager, fake_redis = wired
    base = Flight(
        id=FLIGHT,
        origin="BOG",
        destination="MDE",
        departure_at=datetime(2026, 2, 1, 6, 0, tzinfo=UTC),
        price=100,
        status=FlightStatus.SCHEDULED,
        seat_rows=1,
        seat_cols="AB",
    )

    class Repo:
        async def get(self, _i: str) -> Flight:
            return base

        async def set_status_and_delay(self, _i: str, s: FlightStatus, d: int) -> Flight:
            return base.with_status(s, d)

    use_case = UpdateFlightStatus(Repo(), RedisEventBroker(fake_redis))  # type: ignore[arg-type]
    with TestClient(app) as client:
        app.state.ws_manager = manager
        with client.websocket_connect("/ws/flights") as ws:
            ws.receive_json()
            broker.wait_subscribed(flights_channel())
            delay_minutes = 45 if status is FlightStatus.DELAYED else 0
            _run(use_case.execute(FLIGHT, status, delay_minutes=delay_minutes), broker)
            message = ws.receive_json()
            assert message["type"] == "flight.updated"
            assert message["payload"]["status"] == status.value
            if status is FlightStatus.DELAYED:
                assert message["payload"]["delay_minutes"] == 45


@pytest.mark.parametrize("reason", ["reset", "departed"])
def test_seatmap_client_sees_booked_then_resync(wired, reason: str) -> None:
    app, broker, manager, fake_redis = wired
    publisher = RedisEventBroker(fake_redis)  # type: ignore[arg-type]
    with TestClient(app) as client:
        app.state.ws_manager = manager
        with client.websocket_connect(f"/ws/flights/{FLIGHT}?session_id=other") as ws:
            assert ws.receive_json()["type"] == "snapshot"
            broker.wait_subscribed(flight_channel(FLIGHT))
            _run(publisher.publish(FLIGHT, "seat.booked", {"seat": "1A"}), broker)
            assert ws.receive_json()["type"] == "seat.booked"
            _run(publisher.publish(FLIGHT, "flight.resync", {"reason": reason}), broker)
            resync = ws.receive_json()
            assert resync["type"] == "flight.resync"
            assert resync["payload"]["reason"] == reason


async def test_events_have_increasing_seq_for_a_burst() -> None:
    """Admin actions publish one event per seat with strictly increasing `seq`."""
    import fakeredis

    fake = fakeredis.aioredis.FakeRedis(decode_responses=True)
    publisher = RedisEventBroker(fake)
    seqs = []
    for seat in ["1A", "1B", "2A"]:
        event = await publisher.publish(FLIGHT, "seat.locked", {"seat": seat})
        seqs.append(int(event["seq"]))
    await fake.aclose()
    assert seqs == sorted(seqs) and len(set(seqs)) == 3
    assert json.dumps(seqs)
