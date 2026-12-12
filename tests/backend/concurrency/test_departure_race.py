import asyncio
from datetime import UTC, datetime

from app.application.flight_departure_scheduler import FlightDepartureScheduler
from app.application.mark_flight_departed import MarkFlightDeparted
from app.domain.flights import Flight, FlightStatus


class Repo:
    def __init__(self) -> None:
        self.flight = Flight(
            id="f1",
            origin="BOG",
            destination="MDE",
            departure_at=datetime(2030, 1, 2, 6, 0, tzinfo=UTC),
            price=100,
            status=FlightStatus.SCHEDULED,
            seat_rows=1,
            seat_cols="AB",
        )
        self.cas = asyncio.Lock()

    async def departure_candidates(self, _now: datetime) -> list[Flight]:
        if self.flight.status is FlightStatus.SCHEDULED:
            return [self.flight]
        return []

    async def mark_departed_if_active(
        self, flight_id: str, departure_at: datetime, delay_minutes: int
    ) -> Flight | None:
        async with self.cas:
            if (
                self.flight.id != flight_id
                or self.flight.status is not FlightStatus.SCHEDULED
                or self.flight.departure_at != departure_at
                or self.flight.delay_minutes != delay_minutes
            ):
                return None
            self.flight = self.flight.with_status(FlightStatus.DEPARTED)
            return self.flight

    async def get(self, _flight_id: str) -> Flight:
        return self.flight


class Locks:
    def __init__(self) -> None:
        self.clear_count = 0

    async def clear_all_locks(self, _flight_id: str) -> list[str]:
        self.clear_count += 1
        return ["1A"]

    async def active_locks(self, _flight_id: str, _now_ms: int) -> list[object]:
        return []


class Broker:
    def __init__(self) -> None:
        self.events: list[str] = []

    async def publish(
        self, _flight_id: str, event_type: str, _payload: dict[str, object]
    ) -> dict[str, object]:
        self.events.append(event_type)
        return {}

    async def publish_global(
        self, event_type: str, _payload: dict[str, object]
    ) -> None:
        self.events.append(event_type)


class Bookings:
    async def __call__(self, _flight_id: str) -> list[str]:
        return []


class Simulator:
    async def stop(self, _flight_id: str) -> bool:
        return True


class Clock:
    def now(self) -> datetime:
        return datetime(2030, 1, 2, 7, 0, tzinfo=UTC)


async def test_two_schedulers_publish_departure_once() -> None:
    repo, locks, broker = Repo(), Locks(), Broker()
    marker_a = MarkFlightDeparted(
        repo, locks, broker, Bookings(), Simulator().stop  # type: ignore[arg-type]
    )
    marker_b = MarkFlightDeparted(
        repo, locks, broker, Bookings(), Simulator().stop  # type: ignore[arg-type]
    )
    scheduler_a = FlightDepartureScheduler(repo, marker_a, 5000, Clock())  # type: ignore[arg-type]
    scheduler_b = FlightDepartureScheduler(repo, marker_b, 5000, Clock())  # type: ignore[arg-type]

    await asyncio.gather(scheduler_a.run_once(), scheduler_b.run_once())

    assert repo.flight.status is FlightStatus.DEPARTED
    assert locks.clear_count == 1
    assert broker.events.count("flight.resync") == 1
    assert broker.events.count("flight.updated") == 2
