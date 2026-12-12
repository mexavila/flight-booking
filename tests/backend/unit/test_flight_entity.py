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


@pytest.mark.parametrize(
    "status", [FlightStatus.CANCELLED, FlightStatus.SOLD_OUT, FlightStatus.DEPARTED]
)
def test_flight_not_bookable_for_inactive_statuses(status: FlightStatus) -> None:
    assert _flight(status).status.bookable is False


@pytest.mark.parametrize(
    ("status", "delay_minutes", "now", "expected"),
    [
        (FlightStatus.SCHEDULED, 0, datetime(2026, 1, 2, 5, 59, 59, tzinfo=UTC), False),
        (FlightStatus.SCHEDULED, 0, datetime(2026, 1, 2, 6, 0, tzinfo=UTC), True),
        (FlightStatus.DELAYED, 45, datetime(2026, 1, 2, 6, 44, 59, tzinfo=UTC), False),
        (FlightStatus.DELAYED, 45, datetime(2026, 1, 2, 6, 45, tzinfo=UTC), True),
        (FlightStatus.SOLD_OUT, 0, datetime(2026, 1, 2, 6, 0, tzinfo=UTC), True),
    ],
)
def test_flight_is_departed_at_effective_departure(
    status: FlightStatus, delay_minutes: int, now: datetime, expected: bool
) -> None:
    flight = _flight(status).with_status(status, delay_minutes)

    assert flight.is_departed(now) is expected


def test_cancelled_flight_never_counts_as_departed() -> None:
    now = datetime(2026, 1, 3, 6, 0, tzinfo=UTC)

    assert _flight(FlightStatus.CANCELLED).is_departed(now) is False


def test_departed_status_is_terminal_and_counts_as_departed() -> None:
    now = datetime(2026, 1, 1, 6, 0, tzinfo=UTC)

    assert _flight(FlightStatus.DEPARTED).is_departed(now) is True


def test_is_departed_rejects_naive_now() -> None:
    with pytest.raises(ValueError, match="timezone-aware"):
        _flight(FlightStatus.SCHEDULED).is_departed(datetime(2026, 1, 2, 6, 0))
