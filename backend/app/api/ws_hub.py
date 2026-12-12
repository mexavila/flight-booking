"""WebSocket connection manager: subscribes Redis channels and fans out to local sockets.

One hub per channel; API instances stay stateless because every delta crosses Redis
pub/sub, so any instance can serve any client (horizontal scaling ready).
"""

from __future__ import annotations

import asyncio
import contextlib
import json
from collections.abc import AsyncIterator
from typing import Any, Protocol

from fastapi import WebSocket
from redis.asyncio import Redis


class PubSubLike(Protocol):
    async def subscribe(self, channel: str) -> Any: ...

    def listen(self) -> AsyncIterator[dict[str, Any]]: ...

    async def unsubscribe(self, channel: str) -> Any: ...

    async def aclose(self) -> Any: ...


class PubSubFactory(Protocol):
    """Builds a pubsub bound to the current event loop (real Redis or fake)."""

    def __call__(self) -> PubSubLike: ...


def redis_pubsub_factory(redis: Redis) -> PubSubFactory:
    def factory() -> PubSubLike:
        return redis.pubsub()  # type: ignore[return-value]

    return factory


class ChannelHub:
    """Fan-out for one Redis channel to all locally connected websockets."""

    def __init__(self, pubsub_factory: PubSubFactory, channel: str) -> None:
        self._factory = pubsub_factory
        self._channel = channel
        self._subscribers: set[WebSocket] = set()
        self._lock = asyncio.Lock()
        self._task: asyncio.Task[None] | None = None

    async def add(self, websocket: WebSocket) -> None:
        async with self._lock:
            self._subscribers.add(websocket)
            if self._task is None:
                self._task = asyncio.create_task(self._listen())

    async def remove(self, websocket: WebSocket) -> None:
        async with self._lock:
            self._subscribers.discard(websocket)

    async def _listen(self) -> None:
        pubsub = self._factory()
        await pubsub.subscribe(self._channel)
        try:
            async for message in pubsub.listen():
                if message.get("type") != "message":
                    continue
                await self._broadcast(message["data"])
        finally:
            with contextlib.suppress(Exception):
                await pubsub.unsubscribe(self._channel)
                await pubsub.aclose()

    async def _broadcast(self, data: bytes | str) -> None:
        for ws in list(self._subscribers):
            try:
                await ws.send_text(data if isinstance(data, str) else data.decode())
            except Exception:  # noqa: BLE001  (a dead socket must not break the hub)
                self._subscribers.discard(ws)

    async def aclose(self) -> None:
        if self._task is not None:
            self._task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._task
            self._task = None


def envelope(event_type: str, flight_id: str, seq: int, payload: dict[str, object]) -> str:
    return json.dumps({"type": event_type, "flight_id": flight_id, "seq": seq, "payload": payload})
