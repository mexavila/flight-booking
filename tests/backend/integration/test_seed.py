from datetime import UTC, date, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.flights import FlightStatus
from app.domain.time import to_bogota
from app.infrastructure.models import FlightModel
from app.infrastructure.seed import SEED_END_DATE, build_demo_flights, seed_flights

NOW = datetime(2026, 6, 1, tzinfo=UTC)


async def _count(session: AsyncSession) -> int:
    return int(await session.scalar(select(func.count()).select_from(FlightModel)) or 0)


def test_schedule_covers_five_route_pairs() -> None:
    flights = build_demo_flights(NOW)
    routes = {(f.origin, f.destination) for f in flights}
    assert routes == {
        ("BOG", "MDE"),
        ("MDE", "BOG"),
        ("BOG", "CLO"),
        ("CLO", "BOG"),
        ("BOG", "CTG"),
        ("CTG", "BOG"),
        ("BOG", "MIA"),
        ("MIA", "BOG"),
        ("MDE", "CTG"),
        ("CTG", "MDE"),
    }


def test_schedule_runs_through_february_2027() -> None:
    flights = build_demo_flights(NOW)
    last_departure = max(f.departure_at for f in flights)
    assert to_bogota(last_departure).date() <= SEED_END_DATE
    assert SEED_END_DATE == date(2027, 2, 28)
    # The last week before the end date must be populated (not an early cut-off).
    assert last_departure.date() > SEED_END_DATE.replace(day=21)


def test_schedule_is_large_enough_to_be_useful() -> None:
    flights = build_demo_flights(NOW)
    assert len(flights) > 300


def test_schedule_is_always_in_the_future() -> None:
    flights = build_demo_flights(NOW)
    assert all(f.departure_at > NOW for f in flights)


def test_schedule_covers_every_month_until_the_end() -> None:
    flights = build_demo_flights(NOW)
    local_departures = [to_bogota(f.departure_at) for f in flights]
    months = {(departure.year, departure.month) for departure in local_departures}
    # Jun 2026 .. Feb 2027 inclusive.
    expected = {(2026, 6), (2026, 7), (2026, 8), (2026, 9), (2026, 10), (2026, 11), (2026, 12)}
    expected |= {(2027, 1), (2027, 2)}
    assert expected <= months


def test_schedule_hours_are_bogota_local_times() -> None:
    flights = build_demo_flights(NOW)
    bog_mde_monday = next(
        f for f in flights
        if f.origin == "BOG" and f.destination == "MDE"
        and to_bogota(f.departure_at).date() == date(2026, 6, 1)
    )

    assert to_bogota(bog_mde_monday.departure_at).hour == 6


def test_schedule_has_unique_natural_keys() -> None:
    flights = build_demo_flights(NOW)
    keys = {(f.origin, f.destination, f.departure_at) for f in flights}
    assert len(keys) == len(flights)


def test_schedule_layout_mix() -> None:
    flights = build_demo_flights(NOW)
    layouts = {(f.seat_rows, f.seat_cols) for f in flights}
    assert (30, "ABCDEF") in layouts
    assert (20, "ABCD") in layouts


async def test_seed_inserts_flights_when_empty(db_session: AsyncSession) -> None:
    inserted = await seed_flights(db_session, now=NOW)
    expected = len(build_demo_flights(NOW)) + 3
    assert inserted == expected
    assert await _count(db_session) == expected


async def test_seed_is_idempotent(db_session: AsyncSession) -> None:
    await seed_flights(db_session, now=NOW)
    first = await _count(db_session)
    second = await seed_flights(db_session, now=NOW)
    assert second == 0
    assert await _count(db_session) == first


async def test_seed_never_duplicates_natural_keys(db_session: AsyncSession) -> None:
    """Re-running the incremental seed (several workers, crons, restarts) adds no duplicates."""
    await seed_flights(db_session, now=NOW)
    for _ in range(3):
        assert await seed_flights(db_session, now=NOW) == 0
    rows = await db_session.execute(
        select(FlightModel.origin, FlightModel.destination, FlightModel.departure_at)
    )
    keys = [(origin, destination, departure) for origin, destination, departure in rows]
    assert len(keys) == len(set(keys))


async def test_seed_is_incremental_for_existing_data(db_session: AsyncSession) -> None:
    """A database seeded with an older (small) schedule picks up the new flights."""
    legacy = FlightModel(
        id="legacy-1",
        origin="BOG",
        destination="MDE",
        departure_at=datetime(2026, 6, 2, 6, 0, tzinfo=UTC),
        price=189000,
        status="SCHEDULED",
        seat_rows=30,
        seat_cols="ABCDEF",
    )
    db_session.add(legacy)
    await db_session.commit()

    inserted = await seed_flights(db_session, now=NOW)
    assert inserted > 0
    # The pre-existing flight is untouched (same id, no duplicate row for that key).
    kept = await db_session.get(FlightModel, "legacy-1")
    assert kept is not None
    same_key = await db_session.scalar(
        select(func.count())
        .select_from(FlightModel)
        .where(
            FlightModel.origin == "BOG",
            FlightModel.destination == "MDE",
            FlightModel.departure_at == legacy.departure_at,
        )
    )
    assert same_key == 1


async def test_seed_includes_departed_today_and_soon_demo_flights(
    db_session: AsyncSession,
) -> None:
    now = datetime(2026, 6, 1, 18, 0, tzinfo=UTC)
    await seed_flights(db_session, now=now)
    rows = await db_session.scalars(
        select(FlightModel).where(
            FlightModel.id.in_(["DEMO-PAST", "DEMO-SOON-2", "DEMO-SOON-5"])
        )
    )
    demos = {flight.id: flight for flight in rows}

    assert demos["DEMO-PAST"].status == FlightStatus.SCHEDULED.value
    assert demos["DEMO-PAST"].departure_at < now
    assert to_bogota(demos["DEMO-PAST"].departure_at).date() == to_bogota(now).date()
    assert demos["DEMO-PAST"].to_domain().is_departed(now)
    assert demos["DEMO-SOON-2"].departure_at == now + timedelta(minutes=2)
    assert demos["DEMO-SOON-5"].departure_at == now + timedelta(minutes=5)
    assert demos["DEMO-SOON-2"].status == FlightStatus.SCHEDULED.value
    assert demos["DEMO-SOON-5"].status == FlightStatus.SCHEDULED.value

    all_flights = list(await db_session.scalars(select(FlightModel)))
    assert any(
        f.status == FlightStatus.SCHEDULED.value
        and to_bogota(f.departure_at).date() == to_bogota(now).date()
        and f.departure_at > now
        and not f.id.startswith("DEMO-")
        for f in all_flights
    )
    assert any(
        f.status == FlightStatus.SCHEDULED.value
        and to_bogota(f.departure_at).date() > to_bogota(now).date()
        for f in all_flights
    )


async def test_seed_refreshes_demo_soon_times_without_duplicate_rows(
    db_session: AsyncSession,
) -> None:
    first_now = datetime(2026, 6, 1, 18, 0, tzinfo=UTC)
    second_now = first_now + timedelta(days=1)

    await seed_flights(db_session, now=first_now)
    await seed_flights(db_session, now=second_now)

    for flight_id, minutes in (("DEMO-SOON-2", 2), ("DEMO-SOON-5", 5)):
        flight = await db_session.get(FlightModel, flight_id)
        assert flight is not None
        assert flight.departure_at == second_now + timedelta(minutes=minutes)
    assert await db_session.scalar(
        select(func.count())
        .select_from(FlightModel)
        .where(FlightModel.id.in_(["DEMO-SOON-2", "DEMO-SOON-5"]))
    ) == 2
