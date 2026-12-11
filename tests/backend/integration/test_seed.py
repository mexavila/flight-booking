from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.infrastructure.models import FlightModel
from app.infrastructure.seed import build_demo_flights, seed_flights


def test_build_demo_flights_has_12_on_five_routes() -> None:
    flights = build_demo_flights(datetime(2026, 6, 1, tzinfo=UTC))
    assert len(flights) == 12
    routes = {(f.origin, f.destination) for f in flights}
    assert routes == {
        ("BOG", "MDE"),
        ("BOG", "CLO"),
        ("BOG", "CTG"),
        ("BOG", "MIA"),
        ("MDE", "CTG"),
        ("MDE", "BOG"),
        ("CTG", "BOG"),
    }


def test_build_demo_flights_are_in_the_future() -> None:
    now = datetime(2026, 6, 1, tzinfo=UTC)
    flights = build_demo_flights(now)
    assert all(f.departure_at > now for f in flights)


async def test_seed_inserts_flights_when_empty(db_session: AsyncSession) -> None:
    inserted = await seed_flights(db_session)
    assert inserted == 12
    count = await db_session.scalar(select(func.count()).select_from(FlightModel))
    assert count == 12


async def test_seed_is_idempotent(db_session: AsyncSession) -> None:
    await seed_flights(db_session)
    second = await seed_flights(db_session)
    assert second == 0
    count = await db_session.scalar(select(func.count()).select_from(FlightModel))
    assert count == 12
