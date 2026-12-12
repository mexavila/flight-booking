"""Integration: startup rebuild restores the Redis booked sets from Postgres."""

from __future__ import annotations

from datetime import UTC, datetime
from unittest.mock import patch

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.domain.bookings import Passenger
from app.infrastructure.booking_repository import SqlBookingRepository
from app.infrastructure.models import FlightModel
from app.infrastructure.rebuild import BookedSetRebuilder
from app.infrastructure.redis_lock_store import RedisSeatLockStore

FLIGHT = "f-rebuild"


async def _seed_flight_and_booking(db_session: AsyncSession) -> None:
    db_session.add(
        FlightModel(
            id=FLIGHT,
            origin="BOG",
            destination="MDE",
            departure_at=datetime(2026, 3, 3, 8, 0, tzinfo=UTC),
            price=100,
            status="SCHEDULED",
            seat_rows=2,
            seat_cols="AB",
        )
    )
    await db_session.commit()
    await SqlBookingRepository(db_session).create(
        booking_id="b1",
        code="FB-RB0001",
        flight_id=FLIGHT,
        seats=["1A", "2B"],
        passenger=Passenger(name="Ana", email="ana@example.com"),
        total=200,
        created_at=datetime.now(UTC),
    )


async def test_rebuild_restores_booked_set_from_db(
    db_session: AsyncSession, fake_redis
) -> None:
    await _seed_flight_and_booking(db_session)
    engine = db_session.bind
    factory = async_sessionmaker(engine, expire_on_commit=False)  # type: ignore[arg-type]

    class _Factory:
        def __call__(self):
            return factory()

    store = RedisSeatLockStore(fake_redis, max_seats_per_session=4)
    rebuilder = BookedSetRebuilder(store)

    with patch("app.infrastructure.rebuild.session_factory", return_value=_Factory()):
        refreshed = await rebuilder.rebuild_all()

    assert refreshed == 1
    assert await store.is_booked(FLIGHT, "1A") is True
    assert await store.is_booked(FLIGHT, "2B") is True
    assert await store.is_booked(FLIGHT, "1B") is False


async def test_rebuild_clears_stale_booked_set(db_session: AsyncSession, fake_redis) -> None:
    await _seed_flight_and_booking(db_session)
    store = RedisSeatLockStore(fake_redis, max_seats_per_session=4)
    await store.book(FLIGHT, ["2A"])  # stale entry not backed by the DB

    engine = db_session.bind
    factory = async_sessionmaker(engine, expire_on_commit=False)  # type: ignore[arg-type]

    class _Factory:
        def __call__(self):
            return factory()

    with patch("app.infrastructure.rebuild.session_factory", return_value=_Factory()):
        await BookedSetRebuilder(store).rebuild_all()

    assert await store.is_booked(FLIGHT, "2A") is False
    assert await store.is_booked(FLIGHT, "1A") is True
