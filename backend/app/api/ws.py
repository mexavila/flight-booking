"""WebSocket endpoints. `/ws/flights` (global list); `/ws/flights/{id}` added in P2.5."""

from __future__ import annotations

import asyncio

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from redis.asyncio import Redis

from app.api.ws_hub import ChannelHub, PubSubFactory, envelope, redis_pubsub_factory
from app.infrastructure.redis_broker import flights_channel

router = APIRouter()

IDLE_TIMEOUT_SECONDS = 60


class WsManager:
    """Holds hubs and the pubsub factory for the app lifetime."""

    def __init__(
        self,
        redis: Redis,
        pubsub_factory: PubSubFactory | None = None,
        redis_client: Redis | None = None,
    ) -> None:
        self.redis = redis_client if redis_client is not None else redis
        self._factory = pubsub_factory or redis_pubsub_factory(self.redis)
        self._hubs: dict[str, ChannelHub] = {}

    def hub(self, channel: str) -> ChannelHub:
        if channel not in self._hubs:
            self._hubs[channel] = ChannelHub(self._factory, channel)
        return self._hubs[channel]

    async def aclose(self) -> None:
        for hub in self._hubs.values():
            await hub.aclose()
        self._hubs.clear()


async def _serve(websocket: WebSocket, hub: ChannelHub, channel: str) -> None:
    await websocket.accept()
    await hub.add(websocket)
    await websocket.send_text(envelope("connected", "", 0, {"channel": channel}))
    try:
        while True:
            message = await asyncio.wait_for(
                websocket.receive_json(), timeout=IDLE_TIMEOUT_SECONDS
            )
            if isinstance(message, dict) and message.get("type") == "ping":
                await websocket.send_json({"type": "pong"})
    except (TimeoutError, WebSocketDisconnect):
        pass
    finally:
        await hub.remove(websocket)


@router.websocket("/ws/flights")
async def ws_flights(websocket: WebSocket) -> None:
    manager: WsManager = websocket.app.state.ws_manager
    await _serve(websocket, manager.hub(flights_channel()), flights_channel())
