from datetime import UTC, datetime

import pytest

from app.domain.flight_bookability import EnsureFlightBookable
from app.domain.flights import Flight, FlightStatus
from app.domain.seat_errors import FlightDepartedError, FlightNotBookableError


class FixedClock:
    def __init__(self, now: datetime) -> None:
        self.current = now

    def now(self) -> datetime:
        return self.current


class DepartureMarker:
    def __init__(self, result: Flight | None = None) -> None:
        self.result = result
        self.flight_ids: list[str] = []

    async def execute(self, flight: Flight) -> Flight | None:
        self.flight_ids.append(flight.id)
        return self.result


def _flight(status: FlightStatus, delay_minutes: int = 0) -> Flight:
    return Flight(
        id="f1",
        origin="BOG",
        destination="MDE",
        departure_at=datetime(2030, 1, 2, 6, 0, tzinfo=UTC),
        price=100,
        status=status,
        seat_rows=2,
        seat_cols="AB",
        delay_minutes=delay_minutes,
    )


async def test_delayed_flight_is_bookable_before_effective_departure() -> None:
    marker = DepartureMarker()
    guard = EnsureFlightBookable(
        FixedClock(datetime(2030, 1, 2, 6, 44, 59, tzinfo=UTC)), marker
    )

    assert await guard.execute(_flight(FlightStatus.DELAYED, 45)) == _flight(
        FlightStatus.DELAYED, 45
    )
    assert marker.flight_ids == []


async def test_exact_effective_departure_marks_then_rejects() -> None:
    marker = DepartureMarker(_flight(FlightStatus.DEPARTED))
    guard = EnsureFlightBookable(
        FixedClock(datetime(2030, 1, 2, 6, 45, tzinfo=UTC)), marker
    )

    with pytest.raises(FlightDepartedError):
        await guard.execute(_flight(FlightStatus.DELAYED, 45))

    assert marker.flight_ids == ["f1"]


async def test_cancelled_flight_is_not_marked_departed() -> None:
    marker = DepartureMarker()
    guard = EnsureFlightBookable(
        FixedClock(datetime(2030, 1, 3, 6, 0, tzinfo=UTC)), marker
    )

    with pytest.raises(FlightNotBookableError):
        await guard.execute(_flight(FlightStatus.CANCELLED))

    assert marker.flight_ids == []


async def test_already_departed_flight_is_rejected_without_second_transition() -> None:
    marker = DepartureMarker(_flight(FlightStatus.DEPARTED))
    guard = EnsureFlightBookable(
        FixedClock(datetime(2030, 1, 3, 6, 0, tzinfo=UTC)), marker
    )

    with pytest.raises(FlightDepartedError):
        await guard.execute(_flight(FlightStatus.DEPARTED))

    assert marker.flight_ids == []
