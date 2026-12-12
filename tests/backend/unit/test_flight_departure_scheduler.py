from datetime import UTC, datetime, timedelta

from app.application.flight_departure_scheduler import FlightDepartureScheduler
from app.domain.flights import Flight, FlightStatus


class FixedClock:
    def __init__(self, now: datetime) -> None:
        self.current = now

    def now(self) -> datetime:
        return self.current


class Repo:
    def __init__(self, flights: list[Flight]) -> None:
        self.flights = flights

    async def departure_candidates(self, now: datetime) -> list[Flight]:
        return [
            flight
            for flight in self.flights
            if flight.status
            in (FlightStatus.SCHEDULED, FlightStatus.DELAYED, FlightStatus.SOLD_OUT)
            and flight.departure_at <= now
        ]


class Marker:
    def __init__(self) -> None:
        self.flight_ids: list[str] = []

    async def execute(self, flight: Flight) -> Flight:
        self.flight_ids.append(flight.id)
        return flight.with_status(FlightStatus.DEPARTED)


def _flight(
    flight_id: str,
    status: FlightStatus = FlightStatus.SCHEDULED,
    delay_minutes: int = 0,
    departure_at: datetime = datetime(2030, 1, 2, 6, 0, tzinfo=UTC),
) -> Flight:
    return Flight(
        id=flight_id,
        origin="BOG",
        destination="MDE",
        departure_at=departure_at,
        price=100,
        status=status,
        seat_rows=2,
        seat_cols="AB",
        delay_minutes=delay_minutes,
    )


async def test_scheduler_filters_delay_and_cancelled_flights() -> None:
    now = datetime(2030, 1, 2, 7, 0, tzinfo=UTC)
    repo = Repo(
        [
            _flight("scheduled"),
            _flight("delayed", FlightStatus.DELAYED, delay_minutes=120),
            _flight("cancelled", FlightStatus.CANCELLED),
            _flight("future", departure_at=now + timedelta(hours=1)),
        ]
    )
    marker = Marker()
    scheduler = FlightDepartureScheduler(repo, marker, interval_ms=5000, clock=FixedClock(now))

    await scheduler.run_once()

    assert marker.flight_ids == ["scheduled"]


async def test_scheduler_runs_startup_catch_up_before_background_loop() -> None:
    repo, marker = Repo([_flight("late")]), Marker()
    scheduler = FlightDepartureScheduler(
        repo,
        marker,
        interval_ms=5000,
        clock=FixedClock(datetime(2030, 1, 2, 7, 0, tzinfo=UTC)),
    )

    await scheduler.start()
    await scheduler.stop()

    assert marker.flight_ids == ["late"]
