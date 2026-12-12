"""Integration: per-flight seat WebSocket — snapshot on connect + cross-client deltas.

Covers the "two tabs" phase-gate requirement automatically: client B receives
`seat.locked` the instant client A locks, and never sees A's session id.
"""

from __future__ import annotations

import asyncio
import json
import time
from collections.abc import AsyncIterator
from typing import Any

import fakeredis  # noqa: F401  (available for real-Redis variants)
import pytest
from starlette.testclient import TestClient

from app.api.ws import WsManager
from app.infrastructure.redis_broker import RedisEventBroker, flight_channel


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

    async def snapshot_builder(_flight_id: str, _session_id: str) -> dict:
        return SNAPSHOT

    app = main_module.create_app()
    app.router.lifespan_context = no_background_lifespan
    app.state.seat_snapshot_builder = snapshot_builder
    app.state.redis = fake_redis
    yield app, broker, manager, fake_redis


def test_ws_seat_sends_snapshot_on_connect(wired) -> None:
    app, _broker, manager, _redis = wired
    with TestClient(app) as client:
        app.state.ws_manager = manager
        with client.websocket_connect("/ws/flights/f1?session_id=me") as ws:
            message = ws.receive_json()
            assert message["type"] == "snapshot"
            assert message["payload"]["occupancy"]["total"] == 2
            assert len(message["payload"]["seats"]) == 2


def test_two_clients_receive_seat_locked(wired) -> None:
    app, broker, manager, fake_redis = wired
    # Use the broker adapter directly to publish the delta the lock use case would emit.
    publisher = RedisEventBroker(fake_redis)  # type: ignore[arg-type]

    with TestClient(app) as client:
        app.state.ws_manager = manager
        with client.websocket_connect("/ws/flights/f1?session_id=a") as ws_a:
            ws_a.receive_json()  # snapshot
            with client.websocket_connect("/ws/flights/f1?session_id=b") as ws_b:
                ws_b.receive_json()  # snapshot
                broker.wait_subscribed(flight_channel("f1"))
                run = asyncio.run_coroutine_threadsafe(
                    publisher.publish("f1", "seat.locked", {"seat": "1A", "locked_until": "x"}),
                    broker.loop,  # type: ignore[arg-type]
                )
                run.result(timeout=5)
                msg_a = ws_a.receive_json()
                msg_b = ws_b.receive_json()
                assert msg_a["type"] == "seat.locked"
                assert msg_b["type"] == "seat.locked"
                assert msg_b["payload"]["seat"] == "1A"
                assert "session" not in json.dumps(msg_b["payload"]).lower()


def test_ws_seat_unknown_flight_closes(wired) -> None:
    from app.domain.errors import NotFound

    app, _broker, manager, _redis = wired

    async def builder(_fid: str, _sid: str) -> dict:
        raise NotFound("Vuelo no encontrado")

    app.state.seat_snapshot_builder = builder
    with TestClient(app) as client:
        app.state.ws_manager = manager
        with pytest.raises(Exception):
            with client.websocket_connect("/ws/flights/nope?session_id=x") as ws:
                ws.receive_json()
