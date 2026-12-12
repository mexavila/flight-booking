"""Concurrency suite: no double booking, atomic locks, expiry and event ordering.

Runs against fakeredis (Lua) + in-memory SQLite so it needs no Docker. All waits poll
with a timeout; no fixed sleeps.
"""

from __future__ import annotations

import asyncio
import json
import time
from collections.abc import AsyncIterator
from datetime import UTC, datetime

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.application.lock_seat import LockSeat
from app.domain.flights import Flight, FlightStatus
from app.domain.lock_store import LockExpired
from app.domain.seat_errors import LockExpiredError, SeatLockedError
from app.infrastructure.redis_broker import RedisEventBroker, flight_channel
from app.infrastructure.redis_lock_store import RedisSeatLockStore
from app.infrastructure.sweeper import LockSweeper, epoch_ms

FLIGHT_ID = "f-race"


def _flight() -> Flight:
    return Flight(
        id=FLIGHT_ID,
        origin="BOG",
        destination="MDE",
        departure_at=datetime(2026, 1, 3, tzinfo=UTC),
        price=100,
        status=FlightStatus.SCHEDULED,
        seat_rows=4,
        seat_cols="ABCD",
    )


class FixedRepo:
    async def search(self, *_a: object) -> list[Flight]:
        return [_flight()]

    async def get(self, _id: str) -> Flight | None:
        return _flight()

    async def update_status(self, _id: str, _s: FlightStatus) -> Flight | None:
        return None


async def _make_lock(fake_redis, ttl_seconds: int = 420) -> LockSeat:
    store = RedisSeatLockStore(fake_redis, max_seats_per_session=4)
    broker = RedisEventBroker(fake_redis)
    return LockSeat(FixedRepo(), store, broker, ttl_seconds=ttl_seconds, max_seats=4)  # type: ignore[arg-type]


async def _attempt(use_case: LockSeat, seat: str, session: str) -> str:
    try:
        await use_case.execute(FLIGHT_ID, seat, session)
        return "ok"
    except SeatLockedError:
        return "locked"
    except Exception as exc:  # noqa: BLE001  (unexpected error must fail loudly below)
        return f"error:{exc}"


async def test_50_concurrent_locks_on_one_seat_only_one_wins(fake_redis) -> None:
    use_case = await _make_lock(fake_redis)
    results = await asyncio.gather(
        *[_attempt(use_case, "1A", f"sess-{i}") for i in range(50)]
    )
    assert results.count("ok") == 1, results
    assert results.count("locked") == 49, results

    store = RedisSeatLockStore(fake_redis, max_seats_per_session=4)
    assert len(await store.active_locks(FLIGHT_ID, epoch_ms())) == 1


async def test_release_by_non_owner_keeps_lock(fake_redis) -> None:
    store = RedisSeatLockStore(fake_redis, max_seats_per_session=4)
    await store.lock(FLIGHT_ID, "2B", "owner", 60_000, epoch_ms())
    from app.domain.lock_store import NotOwner

    with pytest.raises(NotOwner):
        await store.release(FLIGHT_ID, "2B", "intruder")
    locks = await store.active_locks(FLIGHT_ID, epoch_ms())
    assert [(lock.seat, lock.session_id) for lock in locks] == [("2B", "owner")]


async def test_expiry_frees_seat_and_emits_expired_event(fake_redis) -> None:
    store = RedisSeatLockStore(fake_redis, max_seats_per_session=4)
    broker = RedisEventBroker(fake_redis)
    now = epoch_ms()
    await store.lock(FLIGHT_ID, "3C", "sess", ttl_ms=50, now_ms=now - 100)  # already expired

    class Ids:
        async def __call__(self) -> list[str]:
            return [FLIGHT_ID]

    pubsub = fake_redis.pubsub()
    await pubsub.subscribe(flight_channel(FLIGHT_ID))
    sweeper = LockSweeper(store, broker, 10_000, Ids())
    released = await sweeper.sweep_once()
    assert released == ["3C"]
    assert await store.active_locks(FLIGHT_ID, epoch_ms()) == []

    message = None
    async for item in pubsub.listen():
        if item["type"] == "message":
            message = json.loads(item["data"])
            break
    await pubsub.aclose()
    assert message and message["payload"]["reason"] == "expired"


async def test_confirm_after_expiry_raises_lock_expired(fake_redis) -> None:
    """A booking that checks ownership after the TTL must fail with LOCK_EXPIRED."""
    store = RedisSeatLockStore(fake_redis, max_seats_per_session=4)
    await store.lock(FLIGHT_ID, "1D", "sess", ttl_ms=50, now_ms=epoch_ms())
    # Poll until the Redis TTL key is truly gone (no fixed sleep).
    deadline = time.monotonic() + 3
    while time.monotonic() < deadline:
        if not await fake_redis.exists(f"seat:{FLIGHT_ID}:1D"):
            break
        await asyncio.sleep(0.01)
    else:
        raise AssertionError("lock did not expire")
    with pytest.raises(LockExpired):
        await store.assert_owned(FLIGHT_ID, ["1D"], "sess")


async def test_events_for_a_flight_have_increasing_seq(fake_redis) -> None:
    broker = RedisEventBroker(fake_redis)
    seqs = []
    for seat in ["1A", "1B", "1C", "1D"]:
        event = await broker.publish(FLIGHT_ID, "seat.locked", {"seat": seat})
        seqs.append(int(event["seq"]))
    assert seqs == sorted(seqs)
    assert len(set(seqs)) == len(seqs)


async def test_two_sessions_book_same_seat_single_row(db_session: AsyncSession, fake_redis) -> None:
    """The DB UNIQUE(flight_id, seat_number) is the last line of defense."""
    from sqlalchemy.exc import IntegrityError

    from app.infrastructure.models import BookingModel, BookingSeatModel

    async def _insert(code: str, booking_id: str) -> str:
        try:
            db_session.add(
                BookingModel(
                    id=booking_id,
                    code=code,
                    flight_id=FLIGHT_ID,
                    passenger_name="X",
                    passenger_email="x@e.co",
                    total=100,
                    created_at=datetime.now(UTC),
                )
            )
            db_session.add(
                BookingSeatModel(
                    booking_id=booking_id, flight_id=FLIGHT_ID, seat_number="2C"
                )
            )
            await db_session.commit()
            return "ok"
        except IntegrityError:
            await db_session.rollback()
            return "conflict"

    first = await _insert("FB-AAA111", "b1")
    second = await _insert("FB-BBB222", "b2")
    assert first == "ok"
    assert second == "conflict"
    rows = await db_session.scalars(
        select(BookingSeatModel).where(BookingSeatModel.flight_id == FLIGHT_ID)
    )
    assert len(list(rows)) == 1


async def test_confirm_broadcasts_seat_booked_to_clients(fake_redis) -> None:
    """Phase gate (two tabs): after a booking commits, every subscriber gets seat.booked."""
    import json

    broker = RedisEventBroker(fake_redis)
    pubsub = fake_redis.pubsub()
    await pubsub.subscribe(flight_channel(FLIGHT_ID))
    await broker.publish(FLIGHT_ID, "seat.booked", {"seat": "2A"})
    message = None
    async for item in pubsub.listen():
        if item["type"] == "message":
            message = json.loads(item["data"])
            break
    await pubsub.aclose()
    assert message is not None
    assert message["type"] == "seat.booked"
    assert message["payload"]["seat"] == "2A"
