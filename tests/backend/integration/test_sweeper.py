"""Integration: the expiry sweeper frees stale locks and emits seat.released(expired).

Uses an injected clock so expiry is deterministic (no fixed sleeps); the background-loop
test polls with a timeout to prove the loop actually runs.
"""

from __future__ import annotations

import asyncio
import json
import time

from app.infrastructure.redis_broker import RedisEventBroker, flight_channel
from app.infrastructure.redis_lock_store import RedisSeatLockStore
from app.infrastructure.sweeper import LockSweeper, epoch_ms

FLIGHT = "f1"


class IdsProvider:
    async def __call__(self) -> list[str]:
        return [FLIGHT]


class FakeClock:
    def __init__(self, start: int) -> None:
        self.value = start

    def __call__(self) -> int:
        return self.value

    def advance(self, ms: int) -> None:
        self.value += ms


def _setup(fake_redis, clock: FakeClock, interval_ms: int = 10_000) -> tuple:
    store = RedisSeatLockStore(fake_redis, max_seats_per_session=4)
    broker = RedisEventBroker(fake_redis)
    sweeper = LockSweeper(store, broker, interval_ms, IdsProvider(), clock=clock)
    return store, broker, sweeper


async def test_sweeper_releases_expired_lock(fake_redis) -> None:
    clock = FakeClock(epoch_ms())
    store, _broker, sweeper = _setup(fake_redis, clock)
    await store.lock(FLIGHT, "1A", "sess-a", ttl_ms=100, now_ms=clock.value)
    clock.advance(200)
    assert await sweeper.sweep_once() == ["1A"]
    assert await store.active_locks(FLIGHT, clock.value) == []


async def test_sweeper_is_idempotent(fake_redis) -> None:
    clock = FakeClock(epoch_ms())
    store, _broker, sweeper = _setup(fake_redis, clock)
    await store.lock(FLIGHT, "1A", "sess-a", ttl_ms=50, now_ms=clock.value)
    clock.advance(100)
    assert await sweeper.sweep_once() == ["1A"]
    assert await sweeper.sweep_once() == []


async def test_sweeper_keeps_active_locks(fake_redis) -> None:
    clock = FakeClock(epoch_ms())
    store, _broker, sweeper = _setup(fake_redis, clock)
    await store.lock(FLIGHT, "1A", "sess-a", ttl_ms=60_000, now_ms=clock.value)
    assert await sweeper.sweep_once() == []
    assert len(await store.active_locks(FLIGHT, clock.value)) == 1


async def test_published_event_has_expired_reason(fake_redis) -> None:
    clock = FakeClock(epoch_ms())
    store, _broker, sweeper = _setup(fake_redis, clock)
    pubsub = fake_redis.pubsub()
    await pubsub.subscribe(flight_channel(FLIGHT))
    await store.lock(FLIGHT, "3C", "sess-a", ttl_ms=50, now_ms=clock.value)
    clock.advance(100)
    await sweeper.sweep_once()
    message = None
    async for item in pubsub.listen():
        if item["type"] == "message":
            message = json.loads(item["data"])
            break
    await pubsub.aclose()
    assert message is not None
    assert message["type"] == "seat.released"
    assert message["payload"]["reason"] == "expired"


async def test_background_loop_freezes_seat_with_real_time(fake_redis) -> None:
    """End-to-end: real TTL (100 ms) + running loop frees the seat; poll, no fixed sleep."""
    store = RedisSeatLockStore(fake_redis, max_seats_per_session=4)
    broker = RedisEventBroker(fake_redis)
    await store.lock(FLIGHT, "2B", "sess-a", ttl_ms=100, now_ms=epoch_ms())
    sweeper = LockSweeper(store, broker, interval_ms=30, flight_ids_provider=IdsProvider())
    await sweeper.start()
    try:
        deadline = time.monotonic() + 3
        while time.monotonic() < deadline:
            if await store.active_locks(FLIGHT, epoch_ms()) == []:
                break
            await asyncio.sleep(0.02)
        else:
            raise AssertionError("seat was not freed by the sweeper loop")
    finally:
        await sweeper.stop()
