from datetime import UTC, datetime

from app.application.mark_flight_departed import MarkFlightDeparted
from app.domain.flights import Flight, FlightStatus


def _flight(status: FlightStatus = FlightStatus.SCHEDULED) -> Flight:
    return Flight(
        id="f1",
        origin="BOG",
        destination="MDE",
        departure_at=datetime(2030, 1, 2, 6, 0, tzinfo=UTC),
        price=100,
        status=status,
        seat_rows=2,
        seat_cols="AB",
    )


class Repo:
    def __init__(self) -> None:
        self.flight = _flight()
        self.calls = 0

    async def mark_departed_if_active(
        self, flight_id: str, departure_at: datetime, delay_minutes: int
    ) -> Flight | None:
        self.calls += 1
        if (
            self.flight.id != flight_id
            or self.flight.status not in (
                FlightStatus.SCHEDULED,
                FlightStatus.DELAYED,
                FlightStatus.SOLD_OUT,
            )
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
        self.cleared = 0

    async def clear_all_locks(self, _flight_id: str) -> list[str]:
        self.cleared += 1
        return ["1B"]

    async def active_locks(self, _flight_id: str, _now_ms: int) -> list[object]:
        return []


class Bookings:
    async def __call__(self, _flight_id: str) -> list[str]:
        return ["1A"]


class Broker:
    def __init__(self) -> None:
        self.events: list[tuple[str, str, dict[str, object]]] = []
        self.global_events: list[tuple[str, dict[str, object]]] = []

    async def publish(
        self, flight_id: str, event_type: str, payload: dict[str, object]
    ) -> dict[str, object]:
        self.events.append((flight_id, event_type, payload))
        return {}

    async def publish_global(
        self, event_type: str, payload: dict[str, object]
    ) -> None:
        self.global_events.append((event_type, payload))


class Simulator:
    def __init__(self) -> None:
        self.stopped: list[str] = []

    async def stop(self, flight_id: str) -> bool:
        self.stopped.append(flight_id)
        return True


async def test_mark_departed_clears_locks_stops_simulation_and_emits_events() -> None:
    repo, locks, broker, simulator = Repo(), Locks(), Broker(), Simulator()
    use_case = MarkFlightDeparted(
        repo, locks, broker, Bookings(), simulator.stop  # type: ignore[arg-type]
    )

    result = await use_case.execute(repo.flight)

    assert result is not None
    assert result.status is FlightStatus.DEPARTED
    assert locks.cleared == 1
    assert simulator.stopped == ["f1"]
    assert [event[1] for event in broker.events] == [
        "flight.updated",
        "flight.resync",
        "flight.occupancy",
    ]
    assert broker.events[1][2] == {"reason": "departed"}
    assert broker.events[2][2] == {"available": 3, "locked": 0, "booked": 1, "total": 4}
    assert [event[0] for event in broker.global_events] == ["flight.updated"]


async def test_mark_departed_is_idempotent_after_compare_and_set() -> None:
    repo, locks, broker, simulator = Repo(), Locks(), Broker(), Simulator()
    use_case = MarkFlightDeparted(
        repo, locks, broker, Bookings(), simulator.stop  # type: ignore[arg-type]
    )

    await use_case.execute(repo.flight)
    await use_case.execute(repo.flight)

    assert repo.calls == 2
    assert locks.cleared == 1
    assert len(broker.events) == 3
    assert simulator.stopped == ["f1"]
