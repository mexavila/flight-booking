"""Idempotent demo seed: 12 flights on 5 routes, departures relative to today."""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime, time, timedelta
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.flights import FlightStatus
from app.infrastructure.db import session_factory
from app.infrastructure.models import FlightModel

# (origin, destination, day_offset, departure_hour, price, seat_rows, seat_cols)
_DEMO_FLIGHTS: list[tuple[str, str, int, int, int, int, str]] = [
    ("BOG", "MDE", 1, 6, 189000, 30, "ABCDEF"),
    ("BOG", "MDE", 2, 14, 210000, 20, "ABCD"),
    ("BOG", "CLO", 1, 9, 245000, 30, "ABCDEF"),
    ("BOG", "CLO", 3, 18, 230000, 20, "ABCD"),
    ("BOG", "CTG", 1, 8, 320000, 30, "ABCDEF"),
    ("BOG", "CTG", 4, 12, 275000, 30, "ABCDEF"),
    ("BOG", "MIA", 2, 7, 890000, 30, "ABCDEF"),
    ("BOG", "MIA", 5, 16, 950000, 30, "ABCDEF"),
    ("MDE", "CTG", 2, 10, 260000, 20, "ABCD"),
    ("MDE", "CTG", 5, 15, 240000, 20, "ABCD"),
    ("MDE", "BOG", 1, 19, 195000, 30, "ABCDEF"),
    ("CTG", "BOG", 3, 11, 305000, 20, "ABCD"),
]


def build_demo_flights(now: datetime | None = None) -> list[FlightModel]:
    base = (now or datetime.now(UTC)).date()
    flights: list[FlightModel] = []
    for origin, destination, offset, hour, price, rows, cols in _DEMO_FLIGHTS:
        departure = datetime.combine(base + timedelta(days=offset), time(hour=hour), tzinfo=UTC)
        flights.append(
            FlightModel(
                id=str(uuid4()),
                origin=origin,
                destination=destination,
                departure_at=departure,
                price=price,
                status=FlightStatus.SCHEDULED.value,
                seat_rows=rows,
                seat_cols=cols,
            )
        )
    return flights


async def seed_flights(session: AsyncSession) -> int:
    """Insert demo flights only if the table is empty. Returns number inserted."""
    existing = await session.scalar(select(FlightModel.id).limit(1))
    if existing is not None:
        return 0
    flights = build_demo_flights()
    session.add_all(flights)
    await session.commit()
    return len(flights)


async def _main() -> None:
    async with session_factory()() as session:
        inserted = await seed_flights(session)
    print(f"seed: inserted {inserted} flights")


if __name__ == "__main__":
    asyncio.run(_main())
