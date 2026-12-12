"""Integration: booking persistence and the UNIQUE(flight_id, seat_number) guard."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.booking_repository import BookingConflict
from app.domain.bookings import Passenger
from app.infrastructure.booking_repository import SqlBookingRepository
from app.infrastructure.models import BookingSeatModel

FLIGHT = "f-book"


def _repo(session: AsyncSession) -> SqlBookingRepository:
    return SqlBookingRepository(session)


async def _create(session: AsyncSession, booking_id: str, code: str, seats: list[str]) -> None:
    await _repo(session).create(
        booking_id=booking_id,
        code=code,
        flight_id=FLIGHT,
        seats=seats,
        passenger=Passenger(name="Ana", email="ana@example.com"),
        total=100 * len(seats),
        created_at=datetime.now(UTC),
    )


async def test_create_persists_booking_and_seats(db_session: AsyncSession) -> None:
    await _create(db_session, "b1", "FB-AAA111", ["1A", "1B"])
    booking = await _repo(db_session).get_by_code("FB-AAA111")
    assert booking is not None
    assert booking.seats == ["1A", "1B"]
    assert booking.flight_id == FLIGHT
    assert booking.total == 200


async def test_duplicate_seat_raises_conflict(db_session: AsyncSession) -> None:
    await _create(db_session, "b1", "FB-AAA111", ["1A"])
    with pytest.raises(BookingConflict):
        await _create(db_session, "b2", "FB-BBB222", ["1A"])
    rows = await db_session.scalars(
        select(BookingSeatModel).where(BookingSeatModel.flight_id == FLIGHT)
    )
    assert len(list(rows)) == 1


async def test_duplicate_code_is_detected(db_session: AsyncSession) -> None:
    await _create(db_session, "b1", "FB-AAA111", ["2A"])
    assert await _repo(db_session).code_exists("FB-AAA111") is True
    assert await _repo(db_session).code_exists("FB-ZZZ999") is False


async def test_get_missing_code_returns_none(db_session: AsyncSession) -> None:
    assert await _repo(db_session).get_by_code("FB-NONE00") is None
