from datetime import UTC, datetime, timedelta

from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.flights import FlightStatus
from app.infrastructure.flight_repository import SqlFlightRepository
from app.infrastructure.models import FlightModel


async def test_departure_candidates_use_indexed_time_and_active_statuses(
    db_session: AsyncSession,
) -> None:
    now = datetime(2030, 1, 2, 7, 0, tzinfo=UTC)
    db_session.add_all(
        [
            FlightModel(
                id="scheduled-due",
                origin="BOG",
                destination="MDE",
                departure_at=now - timedelta(hours=1),
                price=100,
                status=FlightStatus.SCHEDULED.value,
                seat_rows=1,
                seat_cols="AB",
            ),
            FlightModel(
                id="delayed-due",
                origin="BOG",
                destination="MDE",
                departure_at=now - timedelta(hours=1),
                price=100,
                status=FlightStatus.DELAYED.value,
                seat_rows=1,
                seat_cols="AB",
                delay_minutes=120,
            ),
            FlightModel(
                id="cancelled",
                origin="BOG",
                destination="MDE",
                departure_at=now - timedelta(hours=1),
                price=100,
                status=FlightStatus.CANCELLED.value,
                seat_rows=1,
                seat_cols="AB",
            ),
            FlightModel(
                id="future",
                origin="BOG",
                destination="MDE",
                departure_at=now + timedelta(hours=1),
                price=100,
                status=FlightStatus.SCHEDULED.value,
                seat_rows=1,
                seat_cols="AB",
            ),
        ]
    )
    await db_session.commit()
    repository = SqlFlightRepository(db_session)

    candidates = await repository.departure_candidates(now)

    assert {flight.id for flight in candidates} == {"scheduled-due", "delayed-due"}


async def test_departed_compare_and_set_is_idempotent(db_session: AsyncSession) -> None:
    flight = FlightModel(
        id="cas-flight",
        origin="BOG",
        destination="MDE",
        departure_at=datetime(2030, 1, 2, 6, 0, tzinfo=UTC),
        price=100,
        status=FlightStatus.SCHEDULED.value,
        seat_rows=1,
        seat_cols="AB",
    )
    db_session.add(flight)
    await db_session.commit()
    repository = SqlFlightRepository(db_session)
    first = await repository.mark_departed_if_active(
        flight.id, flight.departure_at, flight.delay_minutes
    )
    second = await repository.mark_departed_if_active(
        flight.id, flight.departure_at, flight.delay_minutes
    )

    assert first is not None and first.status is FlightStatus.DEPARTED
    assert second is None
