"""WebSocket endpoints: global flight list and per-flight seat stream.

`/ws/flights/{id}` sends a `snapshot` on connect (seat states + occupancy + seq), then
streams the deltas the broker fans out for that flight. The lock owner's session id is
never sent to other clients â€” clients compare against their own selection.
"""

from __future__ import annotations

import asyncio
from typing import Any

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from redis.asyncio import Redis

from app.api.ws_hub import ChannelHub, PubSubFactory, envelope, redis_pubsub_factory
from app.application.get_seat_map import GetSeatMap
from app.domain.errors import NotFound
from app.infrastructure.booked_seats import SqlBookedSeatsProvider
from app.infrastructure.db import session_factory
from app.infrastructure.flight_repository import SqlFlightRepository
from app.infrastructure.redis_broker import RedisEventBroker, flight_channel, flights_channel
from app.infrastructure.redis_lock_store import RedisSeatLockStore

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


async def _pump(websocket: WebSocket, hub: ChannelHub) -> None:
    """Heartbeat/idle loop: replies to pings, closes on idle timeout or client drop."""
    try:
        while True:
            message = await asyncio.wait_for(
                websocket.receive_json(), timeout=IDLE_TIMEOUT_SECONDS
            )
            if isinstance(message, dict) and message.get("type") == "ping":
                await websocket.send_json({"type": "pong"})
    finally:
        await hub.remove(websocket)


async def _serve(websocket: WebSocket, hub: ChannelHub, channel: str) -> None:
    await websocket.accept()
    await hub.add(websocket)
    await websocket.send_text(envelope("connected", "", 0, {"channel": channel}))
    try:
        await _pump(websocket, hub)
    except (TimeoutError, WebSocketDisconnect):
        pass


def _session_id(websocket: WebSocket) -> str:
    return websocket.query_params.get("session_id") or websocket.headers.get(
        "X-Session-Id", "anonymous"
    )


async def build_seat_snapshot_payload(
    app_redis: Redis, flight_id: str, session_id: str
) -> dict[str, Any]:
    broker = RedisEventBroker(app_redis)
    store = RedisSeatLockStore(app_redis)
    async with session_factory()() as session:
        use_case = GetSeatMap(
            SqlFlightRepository(session),
            store,
            SqlBookedSeatsProvider(session),
            broker.current_seq,
        )
        snapshot = await use_case.execute(flight_id, session_id)
    return {
        "seats": [
            {
                "seat": s.seat,
                "state": s.state.value,
                "locked_until": s.locked_until.isoformat() if s.locked_until else None,
                "mine": s.mine,
            }
            for s in snapshot.seats
        ],
        "occupancy": {
            "available": snapshot.available,
            "locked": snapshot.locked,
            "booked": snapshot.booked,
            "total": snapshot.total,
        },
        "seq": snapshot.seq,
    }


async def _snapshot_via_app(
    websocket: WebSocket, flight_id: str, session_id: str
) -> dict[str, Any]:
    builder = getattr(websocket.app.state, "seat_snapshot_builder", None)
    if builder is not None:
        result: dict[str, Any] = await builder(flight_id, session_id)
        return result
    return await build_seat_snapshot_payload(websocket.app.state.redis, flight_id, session_id)


@router.websocket("/ws/flights")
async def ws_flights(websocket: WebSocket) -> None:
    manager: WsManager = websocket.app.state.ws_manager
    await _serve(websocket, manager.hub(flights_channel()), flights_channel())


@router.websocket("/ws/flights/{flight_id}")
async def ws_flight_seats(websocket: WebSocket, flight_id: str) -> None:
    manager: WsManager = websocket.app.state.ws_manager
    channel = flight_channel(flight_id)
    await websocket.accept()
    hub = manager.hub(channel)
    try:
        payload = await _snapshot_via_app(websocket, flight_id, _session_id(websocket))
    except NotFound:
        await websocket.close(code=4404)
        return
    await hub.add(websocket)
    await websocket.send_text(
        envelope("snapshot", flight_id, int(payload["seq"]), payload)
    )
    try:
        await _pump(websocket, hub)
    except (TimeoutError, WebSocketDisconnect):
        pass
