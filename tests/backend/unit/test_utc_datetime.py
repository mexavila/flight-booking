from datetime import UTC, datetime, timedelta, timezone

import pytest
from sqlalchemy.exc import StatementError
from sqlalchemy.ext.asyncio import AsyncSession

from app.infrastructure.models import FlightModel


async def test_flight_departure_round_trips_as_aware_utc(db_session: AsyncSession) -> None:
    departure = datetime(2026, 12, 12, 10, 0, tzinfo=timezone(timedelta(hours=5)))
    flight = FlightModel(
        id="utc-roundtrip",
        origin="BOG",
        destination="MDE",
        departure_at=departure,
        price=100,
        status="SCHEDULED",
        seat_rows=1,
        seat_cols="A",
    )
    db_session.add(flight)
    await db_session.commit()
    await db_session.refresh(flight)

    assert flight.departure_at == datetime(2026, 12, 12, 5, 0, tzinfo=UTC)
    assert flight.departure_at.tzinfo is UTC


async def test_flight_departure_rejects_naive_datetime(db_session: AsyncSession) -> None:
    db_session.add(
        FlightModel(
            id="utc-naive",
            origin="BOG",
            destination="MDE",
            departure_at=datetime(2026, 12, 12, 5, 0),
            price=100,
            status="SCHEDULED",
            seat_rows=1,
            seat_cols="A",
        )
    )

    with pytest.raises(StatementError, match="timezone-aware"):
        await db_session.commit()
