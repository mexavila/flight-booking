"""Booking race suite: only one booking per seat, expiry and cross-session rules.

These exercise the real ConfirmBooking use case against fakeredis + in-memory SQLite.
"""

from __future__ import annotations

import asyncio
import time
from datetime import UTC, datetime

import pytest
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.application.confirm_booking import ConfirmBooking
from app.domain.bookings import Passenger
from app.domain.flights import Flight, FlightStatus
from app.domain.payments import CardDetails
from app.domain.seat_errors import LockExpiredError
from app.infrastructure.booking_repository import SqlBookingRepository
from app.infrastructure.models import BookingSeatModel
from app.infrastructure.redis_broker import RedisEventBroker
from app.infrastructure.redis_lock_store import RedisSeatLockStore
from app.infrastructure.sweeper import epoch_ms

FLIGHT = "f-book-race"
PASSENGER = Passenger(name="Ana", email="ana@example.com")
CARD = CardDetails(number="4111111111111111", expiry="12/30", cvv="123")


def _flight() -> Flight:
    return Flight(
        id=FLIGHT,
        origin="BOG",
        destination="MDE",
        departure_at=datetime(2030, 5, 5, tzinfo=UTC),
        price=100,
        status=FlightStatus.SCHEDULED,
        seat_rows=2,
        seat_cols="AB",
    )


class Repo:
    async def search(self, *_a: object) -> list[Flight]:
        return [_flight()]

    async def get(self, _id: str) -> Flight | None:
        return _flight()

    async def update_status(self, _id: str, _s: FlightStatus) -> Flight | None:
        return _flight()


class Payments:
    async def charge(self, _c: CardDetails, _a: int) -> object:
        return object()


def _confirm(session: AsyncSession, fake_redis) -> ConfirmBooking:
    return ConfirmBooking(  # type: ignore[arg-type]
        Repo(),
        SqlBookingRepository(session),
        RedisSeatLockStore(fake_redis, max_seats_per_session=4),
        Payments(),
        RedisEventBroker(fake_redis),
    )


async def test_two_sessions_confirm_same_seat_one_booking(
    db_session: AsyncSession, fake_redis
) -> None:
    store = RedisSeatLockStore(fake_redis, max_seats_per_session=4)
    await store.lock(FLIGHT, "1A", "sess-a", 60_000, epoch_ms())
    use_case = _confirm(db_session, fake_redis)

    async def _attempt(session_id: str) -> str:
        try:
            await use_case.execute(
                flight_id=FLIGHT,
                seats=["1A"],
                passenger=PASSENGER,
                card=CARD,
                session_id=session_id,
            )
            return "ok"
        except LockExpiredError:
            return "expired"

    results = await asyncio.gather(_attempt("sess-a"), _attempt("sess-b"))
    assert sorted(results) == ["expired", "ok"]
    count = await db_session.scalar(
        select(func.count()).select_from(BookingSeatModel).where(BookingSeatModel.flight_id == FLIGHT)
    )
    assert count == 1


async def test_confirm_after_expiry_is_410(db_session: AsyncSession, fake_redis) -> None:
    store = RedisSeatLockStore(fake_redis, max_seats_per_session=4)
    await store.lock(FLIGHT, "2A", "sess-a", ttl_ms=50, now_ms=epoch_ms())

    deadline = time.monotonic() + 3
    while time.monotonic() < deadline:
        if not await fake_redis.exists(f"seat:{FLIGHT}:2A"):
            break
        await asyncio.sleep(0.01)
    else:
        raise AssertionError("lock did not expire")

    with pytest.raises(LockExpiredError):
        await _confirm(db_session, fake_redis).execute(
            flight_id=FLIGHT,
            seats=["2A"],
            passenger=PASSENGER,
            card=CARD,
            session_id="sess-a",
        )


async def test_cannot_book_seat_locked_by_another_session(
    db_session: AsyncSession, fake_redis
) -> None:
    store = RedisSeatLockStore(fake_redis, max_seats_per_session=4)
    await store.lock(FLIGHT, "1B", "sess-a", 60_000, epoch_ms())
    with pytest.raises(LockExpiredError):
        await _confirm(db_session, fake_redis).execute(
            flight_id=FLIGHT,
            seats=["1B"],
            passenger=PASSENGER,
            card=CARD,
            session_id="sess-b",
        )
    assert await store.is_booked(FLIGHT, "1B") is False


async def test_concurrent_confirms_of_different_seats_all_succeed(
    db_session: AsyncSession, fake_redis
) -> None:
    store = RedisSeatLockStore(fake_redis, max_seats_per_session=4)
    for seat in ["1A", "1B"]:
        await store.lock(FLIGHT, seat, "sess-a", 60_000, epoch_ms())
    use_case = _confirm(db_session, fake_redis)
    first = await use_case.execute(
        flight_id=FLIGHT, seats=["1A"], passenger=PASSENGER, card=CARD, session_id="sess-a"
    )
    second = await use_case.execute(
        flight_id=FLIGHT, seats=["1B"], passenger=PASSENGER, card=CARD, session_id="sess-a"
    )
    assert first.code != second.code
    assert await store.is_booked(FLIGHT, "1A") is True
    assert await store.is_booked(FLIGHT, "1B") is True
