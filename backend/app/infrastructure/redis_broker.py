"""Redis pub/sub event broker: per-flight `seq` via INCR, envelope build + publish."""

from __future__ import annotations

import json
from datetime import UTC, datetime

from redis.asyncio import Redis


def flight_channel(flight_id: str) -> str:
    return f"flight:{flight_id}"


def flights_channel() -> str:
    return "flights"


def seq_key(flight_id: str) -> str:
    return f"flight:{flight_id}:seq"


class RedisEventBroker:
    def __init__(self, redis: Redis) -> None:
        self._redis = redis

    async def next_seq(self, flight_id: str) -> int:
        return int(await self._redis.incr(seq_key(flight_id)))

    async def current_seq(self, flight_id: str) -> int:
        value = await self._redis.get(seq_key(flight_id))
        return int(value) if value is not None else 0

    async def publish(
        self, flight_id: str, event_type: str, payload: dict[str, object]
    ) -> dict[str, object]:
        seq = await self.next_seq(flight_id)
        envelope: dict[str, object] = {
            "type": event_type,
            "flight_id": flight_id,
            "seq": seq,
            "ts": datetime.now(UTC).isoformat(),
            "payload": payload,
        }
        await self._redis.publish(flight_channel(flight_id), json.dumps(envelope))
        return envelope

    async def publish_global(self, event_type: str, payload: dict[str, object]) -> None:
        envelope: dict[str, object] = {
            "type": event_type,
            "flight_id": str(payload.get("id", "")),
            "seq": 0,
            "ts": datetime.now(UTC).isoformat(),
            "payload": payload,
        }
        await self._redis.publish(flights_channel(), json.dumps(envelope))
