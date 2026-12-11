from datetime import UTC, datetime

import pytest

from app.domain.flights import Flight, FlightStatus


def _flight(status: FlightStatus) -> Flight:
    return Flight(
        id="f1",
        origin="BOG",
        destination="MDE",
        departure_at=datetime(2026, 1, 2, 6, 0, tzinfo=UTC),
        price=189000,
        status=status,
        seat_rows=30,
        seat_cols="ABCDEF",
    )


def test_flight_total_seats_equals_rows_times_columns() -> None:
    assert _flight(FlightStatus.SCHEDULED).total_seats == 180


def test_flight_total_seats_20x4() -> None:
    flight = Flight("f2", "BOG", "CLO", datetime(2026, 1, 2, tzinfo=UTC), 1, FlightStatus.SCHEDULED, 20, "ABCD")
    assert flight.total_seats == 80


@pytest.mark.parametrize("status", [FlightStatus.SCHEDULED, FlightStatus.DELAYED])
def test_flight_bookable_for_active_statuses(status: FlightStatus) -> None:
    assert _flight(status).status.bookable is True


@pytest.mark.parametrize("status", [FlightStatus.CANCELLED, FlightStatus.SOLD_OUT])
def test_flight_not_bookable_for_inactive_statuses(status: FlightStatus) -> None:
    assert _flight(status).status.bookable is False
