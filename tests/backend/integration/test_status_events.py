"""Integration: PATCH status emits `flight.updated` received by a list WS client.

Uses a thread-safe in-memory pub/sub bridged through the real RedisEventBroker so the
whole chain (use case -> broker -> channel -> hub -> socket) is exercised.
"""

from __future__ import annotations

import asyncio
import json
import time
from collections.abc import AsyncIterator
from typing import Any

import pytest
from starlette.testclient import TestClient

from app.api.ws import WsManager
from app.domain.flights import FlightStatus
from app.infrastructure.redis_broker import RedisEventBroker, flights_channel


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
    """In-memory pub/sub bound to the app loop; publish() is thread-safe."""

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
    """Bridge implementing the bits RedisEventBroker needs (INCR + PUBLISH)."""

    def __init__(self, broker: Broker) -> None:
        self._broker = broker
        self._seq = 0

    async def incr(self, _key: str) -> int:
        self._seq += 1
        return self._seq

    async def get(self, _key: str) -> None:
        return None

    async def publish(self, channel: str, data: str) -> None:
        # Called from the WS portal thread -> thread-safe dispatch.
        self._broker.publish(channel, data)


class StubRepo:
    def __init__(self, flight: Any) -> None:
        self._flight = flight

    async def get(self, _flight_id: str) -> Any:
        return self._flight

    async def update_status(self, _flight_id: str, status: FlightStatus) -> Any:
        return self._flight.__class__(**{**self._flight.__dict__, "status": status})


@pytest.fixture
def wired(no_background_lifespan):
    from app import main as main_module

    broker = Broker()
    manager = WsManager(redis=None, pubsub_factory=broker.factory)  # type: ignore[arg-type]
    app = main_module.create_app()
    app.router.lifespan_context = no_background_lifespan
    yield app, broker, manager, FakeRedis(broker)


def test_patch_status_broadcasts_flight_updated(wired) -> None:
    from app.application.update_flight_status import UpdateFlightStatus
    from app.domain.flights import Flight
    from datetime import UTC, datetime

    app, broker, manager, fake_redis = wired
    flight = Flight(
        id="f1",
        origin="BOG",
        destination="MDE",
        departure_at=datetime(2026, 1, 3, 6, 0, tzinfo=UTC),
        price=189000,
        status=FlightStatus.SCHEDULED,
        seat_rows=30,
        seat_cols="ABCDEF",
    )
    use_case = UpdateFlightStatus(StubRepo(flight), RedisEventBroker(fake_redis))  # type: ignore[arg-type]

    with TestClient(app) as client:
        app.state.ws_manager = manager
        with client.websocket_connect("/ws/flights") as ws:
            assert ws.receive_json()["type"] == "connected"
            broker.wait_subscribed(flights_channel())
            # Exercise the use case on the SAME loop that runs the socket.
            run = asyncio.run_coroutine_threadsafe(
                use_case.execute("f1", FlightStatus.DELAYED, delay_minutes=30), broker.loop  # type: ignore[arg-type]
            )
            run.result(timeout=5)
            message = ws.receive_json()
            assert message["type"] == "flight.updated"
            assert message["payload"]["status"] == "DELAYED"
            assert json.dumps(message)  # JSON-serialisable envelope
