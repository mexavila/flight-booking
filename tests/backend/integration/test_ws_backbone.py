"""Integration tests for the realtime backbone (fake pubsub + WebSocket test client).

The hub receives a pubsub factory that runs on the application's event loop, so a
publish from the test thread is delivered without cross-loop gymnastics.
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
            payload = await self._queue.get()
            yield {"type": "message", "data": payload}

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

    def publish(self, channel: str, message: dict[str, Any]) -> None:
        assert self.loop is not None, "no client subscribed yet"
        data = json.dumps(message)
        for client in list(self.clients):
            if client.channel == channel:
                self.loop.call_soon_threadsafe(client._queue.put_nowait, data)


@pytest.fixture
def ws_app(no_background_lifespan):
    from app import main as main_module

    broker = Broker()
    manager = WsManager(redis=None, pubsub_factory=broker.factory)  # type: ignore[arg-type]
    app = main_module.create_app()
    app.router.lifespan_context = no_background_lifespan
    yield app, broker, manager


def test_ws_connects_and_receives_published_global_event(ws_app) -> None:
    app, broker, manager = ws_app
    with TestClient(app) as client:
        app.state.ws_manager = manager  # lifespan() replaces it on startup
        with client.websocket_connect("/ws/flights") as ws:
            assert ws.receive_json()["type"] == "connected"
            broker.wait_subscribed("flights")
            broker.publish("flights", {"type": "flight.updated", "payload": {}})
            assert ws.receive_json()["type"] == "flight.updated"


def test_ws_ping_returns_pong(ws_app) -> None:
    app, _broker, manager = ws_app
    with TestClient(app) as client:
        app.state.ws_manager = manager
        with client.websocket_connect("/ws/flights") as ws:
            ws.receive_json()  # connected
            ws.send_json({"type": "ping"})
            assert ws.receive_json() == {"type": "pong"}
