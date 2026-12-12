"""Idempotent demo seed: daily schedules on 5 route pairs from today until Feb 2027.

The list is generated (not stored) so the demo always has bookable dates in the future.
`seed_flights` is incremental: it inserts only the flights whose natural key
(origin, destination, departure_at) is missing, so an already-seeded database picks up
new dates without touching existing rows (and without duplicating data).
"""

from __future__ import annotations

import asyncio
from datetime import UTC, date, datetime, time, timedelta
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.flights import FlightStatus
from app.domain.time import BOGOTA, bogota_today
from app.infrastructure.db import session_factory
from app.infrastructure.models import FlightModel

# End of the seeded schedule (inclusive).
SEED_END_DATE = date(2027, 2, 28)

# Weekly cadence per route: (origin, destination, weekday 0=Mon..6=Sun, hour, price, rows, cols)
_ROUTE_SCHEDULE: list[tuple[str, str, int, int, int, int, str]] = [
    # BOG ↔ MDE (alta frecuencia)
    ("BOG", "MDE", 0, 6, 189000, 30, "ABCDEF"),
    ("BOG", "MDE", 1, 14, 210000, 20, "ABCD"),
    ("BOG", "MDE", 3, 7, 199000, 30, "ABCDEF"),
    ("BOG", "MDE", 5, 18, 175000, 20, "ABCD"),
    ("MDE", "BOG", 0, 19, 195000, 30, "ABCDEF"),
    ("MDE", "BOG", 2, 8, 185000, 30, "ABCDEF"),
    ("MDE", "BOG", 4, 16, 215000, 20, "ABCD"),
    # BOG ↔ CLO
    ("BOG", "CLO", 0, 9, 245000, 30, "ABCDEF"),
    ("BOG", "CLO", 2, 18, 230000, 20, "ABCD"),
    ("BOG", "CLO", 4, 11, 255000, 30, "ABCDEF"),
    ("CLO", "BOG", 1, 7, 240000, 30, "ABCDEF"),
    ("CLO", "BOG", 3, 17, 225000, 20, "ABCD"),
    # BOG ↔ CTG
    ("BOG", "CTG", 0, 8, 320000, 30, "ABCDEF"),
    ("BOG", "CTG", 3, 12, 275000, 30, "ABCDEF"),
    ("BOG", "CTG", 6, 15, 310000, 20, "ABCD"),
    ("CTG", "BOG", 1, 11, 305000, 20, "ABCD"),
    ("CTG", "BOG", 4, 19, 295000, 30, "ABCDEF"),
    # BOG ↔ MIA (internacional)
    ("BOG", "MIA", 1, 7, 890000, 30, "ABCDEF"),
    ("BOG", "MIA", 4, 16, 950000, 30, "ABCDEF"),
    ("MIA", "BOG", 2, 9, 905000, 30, "ABCDEF"),
    ("MIA", "BOG", 5, 20, 975000, 20, "ABCD"),
    # MDE ↔ CTG
    ("MDE", "CTG", 1, 10, 260000, 20, "ABCD"),
    ("MDE", "CTG", 5, 15, 240000, 20, "ABCD"),
    ("CTG", "MDE", 2, 13, 250000, 20, "ABCD"),
    ("CTG", "MDE", 6, 9, 265000, 30, "ABCDEF"),
]


def _departure_days(start: date, end: date, weekday: int) -> list[date]:
    """All dates in [start, end] that fall on `weekday` (0=Monday)."""
    first = start + timedelta(days=(weekday - start.weekday()) % 7)
    days: list[date] = []
    current = first
    while current <= end:
        days.append(current)
        current += timedelta(days=7)
    return days


def build_demo_flights(
    now: datetime | None = None, end_date: date | None = None
) -> list[FlightModel]:
    """Generate the schedule from `now` (exclusive lower bound) up to `end_date` inclusive."""
    current = _as_utc(now)
    start = bogota_today(current)
    end = end_date or SEED_END_DATE
    flights: list[FlightModel] = []
    for origin, destination, weekday, hour, price, rows, cols in _ROUTE_SCHEDULE:
        for day in _departure_days(start, end, weekday):
            departure = datetime.combine(day, time(hour=hour), tzinfo=BOGOTA).astimezone(UTC)
            if departure <= current:
                continue  # never seed a flight that already departed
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
    flights.sort(key=lambda f: (f.departure_at, f.origin, f.destination))
    return flights


def _build_departure_demo_flights(now: datetime) -> list[FlightModel]:
    today = bogota_today(now)
    departed_at = datetime.combine(today, time(hour=6), tzinfo=BOGOTA).astimezone(UTC)
    if departed_at >= now:
        departed_at -= timedelta(days=1)
    return [
        FlightModel(
            id="DEMO-PAST",
            origin="BOG",
            destination="MDE",
            departure_at=departed_at,
            price=189000,
            status=FlightStatus.SCHEDULED.value,
            seat_rows=2,
            seat_cols="AB",
        ),
        FlightModel(
            id="DEMO-SOON-2",
            origin="BOG",
            destination="MDE",
            departure_at=now + timedelta(minutes=2),
            price=189000,
            status=FlightStatus.SCHEDULED.value,
            seat_rows=2,
            seat_cols="AB",
        ),
        FlightModel(
            id="DEMO-SOON-5",
            origin="BOG",
            destination="MDE",
            departure_at=now + timedelta(minutes=5),
            price=189000,
            status=FlightStatus.SCHEDULED.value,
            seat_rows=2,
            seat_cols="AB",
        ),
    ]


async def seed_flights(session: AsyncSession, now: datetime | None = None) -> int:
    """Insert missing demo flights; returns how many were added (incremental + idempotent).

    `now` is injectable so the result is deterministic in tests.
    """
    current = _as_utc(now)
    candidates = build_demo_flights(current)
    demo_flights = _build_departure_demo_flights(current)
    existing = await session.execute(
        select(FlightModel.origin, FlightModel.destination, FlightModel.departure_at)
    )
    # Normalise to naive UTC: some drivers (SQLite) return naive datetimes.
    present = {
        (origin, destination, _naive_utc(departure))
        for origin, destination, departure in existing
    }
    missing = [
        f
        for f in candidates
        if (f.origin, f.destination, _naive_utc(f.departure_at)) not in present
    ]
    if missing:
        session.add_all(missing)

    demo_rows = await session.scalars(
        select(FlightModel).where(FlightModel.id.in_([f.id for f in demo_flights]))
    )
    existing_demos = {flight.id: flight for flight in demo_rows}
    added_demos = 0
    demos_changed = False
    for demo in demo_flights:
        existing_demo = existing_demos.get(demo.id)
        if existing_demo is None:
            session.add(demo)
            added_demos += 1
            continue
        demos_changed |= any(
            (
                existing_demo.origin != demo.origin,
                existing_demo.destination != demo.destination,
                existing_demo.departure_at != demo.departure_at,
                existing_demo.price != demo.price,
                existing_demo.status != demo.status,
                existing_demo.seat_rows != demo.seat_rows,
                existing_demo.seat_cols != demo.seat_cols,
                existing_demo.delay_minutes != 0,
            )
        )
        existing_demo.origin = demo.origin
        existing_demo.destination = demo.destination
        existing_demo.departure_at = demo.departure_at
        existing_demo.price = demo.price
        existing_demo.status = demo.status
        existing_demo.seat_rows = demo.seat_rows
        existing_demo.seat_cols = demo.seat_cols
        existing_demo.delay_minutes = 0

    if missing or added_demos or demos_changed:
        await session.commit()
    return len(missing) + added_demos


def _as_utc(value: datetime | None) -> datetime:
    current = value or datetime.now(UTC)
    if current.tzinfo is None or current.utcoffset() is None:
        raise ValueError("now must be timezone-aware")
    return current.astimezone(UTC)


def _naive_utc(value: datetime) -> datetime:
    """Aware/naive datetime → naive UTC, so keys from different drivers compare equal."""
    if value.tzinfo is None:
        return value
    return value.astimezone(UTC).replace(tzinfo=None)


async def _main() -> None:
    async with session_factory()() as session:
        inserted = await seed_flights(session)
    print(f"seed: inserted {inserted} flights (through {SEED_END_DATE.isoformat()})")


if __name__ == "__main__":
    asyncio.run(_main())
