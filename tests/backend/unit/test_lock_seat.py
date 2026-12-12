"""Unit tests for LockSeat / ReleaseSeat with fakes."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from app.application.lock_seat import LockSeat
from app.application.release_seat import ReleaseSeat
from app.domain.flights import Flight, FlightStatus
from app.domain.seat_errors import (
    FlightDepartedError,
    FlightNotBookableError,
    InvalidSeatError,
    MaxSeatsError,
    NotOwnerError,
    SeatBookedError,
    SeatLockedError,
)
from tests.backend.unit.locks.fake_store import FakeSeatLockStore


def _flight(
    status: FlightStatus = FlightStatus.SCHEDULED,
    departure_at: datetime = datetime(2030, 1, 2, tzinfo=UTC),
    delay_minutes: int = 0,
) -> Flight:
    return Flight(
        id="f1",
        origin="BOG",
        destination="MDE",
        departure_at=departure_at,
        price=100,
        status=status,
        seat_rows=2,
        seat_cols="ABC",
        delay_minutes=delay_minutes,
    )


class FakeRepo:
    def __init__(self, flight: Flight | None) -> None:
        self._flight = flight

    async def search(self, *_a: object) -> list[Flight]:
        return []

    async def get(self, _id: str) -> Flight | None:
        return self._flight

    async def update_status(self, _id: str, _status: FlightStatus) -> Flight | None:
        return None

    async def mark_departed_if_active(
        self, _id: str, _departure_at: datetime, _delay_minutes: int
    ) -> Flight | None:
        if self._flight is None or self._flight.status not in (
            FlightStatus.SCHEDULED,
            FlightStatus.DELAYED,
            FlightStatus.SOLD_OUT,
        ):
            return None
        self._flight = self._flight.with_status(FlightStatus.DEPARTED)
        return self._flight


class FakeBroker:
    def __init__(self) -> None:
        self.events: list[tuple[str, str, dict[str, object]]] = []
        self.global_events: list[tuple[str, dict[str, object]]] = []

    async def publish(self, flight_id: str, event_type: str, payload: dict[str, object]) -> dict:
        self.events.append((flight_id, event_type, payload))
        return {}

    async def publish_global(self, event_type: str, payload: dict[str, object]) -> None:
        self.global_events.append((event_type, payload))


def _lock_seat(
    store: FakeSeatLockStore,
    broker: FakeBroker,
    status=FlightStatus.SCHEDULED,
    clock=None,
    departure_marker=None,
) -> LockSeat:
    repo = FakeRepo(_flight(status))
    return LockSeat(
        repo,
        store,
        broker,
        clock=clock,
        departure_marker=departure_marker or FakeDepartureMarker(repo),
    )  # type: ignore[arg-type]


class FakeDepartureMarker:
    def __init__(self, repo: FakeRepo) -> None:
        self._repo = repo

    async def execute(self, flight: Flight) -> Flight | None:
        return await self._repo.mark_departed_if_active(
            flight.id, flight.departure_at, flight.delay_minutes
        )


async def test_lock_publishes_seat_locked() -> None:
    store, broker = FakeSeatLockStore(), FakeBroker()
    expires = await _lock_seat(store, broker).execute("f1", "1A", "me")
    assert expires > 0
    assert broker.events[0][1] == "seat.locked"
    assert broker.events[0][2]["seat"] == "1A"


async def test_lock_same_seat_other_session_is_409() -> None:
    store, broker = FakeSeatLockStore(), FakeBroker()
    await _lock_seat(store, broker).execute("f1", "1A", "me")
    with pytest.raises(SeatLockedError):
        await _lock_seat(store, broker).execute("f1", "1A", "other")


async def test_lock_own_seat_toggles_release() -> None:
    store, broker = FakeSeatLockStore(), FakeBroker()
    use_case = _lock_seat(store, broker)
    await use_case.execute("f1", "1A", "me")
    expires = await use_case.execute("f1", "1A", "me")
    assert expires == 0
    assert broker.events[-1][1] == "seat.released"


async def test_lock_booked_seat_is_409() -> None:
    store, broker = FakeSeatLockStore(), FakeBroker()
    await store.book("f1", ["1A"])
    with pytest.raises(SeatBookedError):
        await _lock_seat(store, broker).execute("f1", "1A", "me")


async def test_lock_beyond_max_is_422() -> None:
    store, broker = FakeSeatLockStore(), FakeBroker()
    use_case = _lock_seat(store, broker)
    for seat in ["1A", "1B", "1C", "2A"]:
        await use_case.execute("f1", seat, "me")
    with pytest.raises(MaxSeatsError):
        await use_case.execute("f1", "2B", "me")


async def test_lock_invalid_seat_is_422() -> None:
    store, broker = FakeSeatLockStore(), FakeBroker()
    with pytest.raises(InvalidSeatError):
        await _lock_seat(store, broker).execute("f1", "9Z", "me")


async def test_lock_on_cancelled_flight_is_409() -> None:
    store, broker = FakeSeatLockStore(), FakeBroker()
    with pytest.raises(FlightNotBookableError):
        await _lock_seat(store, broker, FlightStatus.CANCELLED).execute("f1", "1A", "me")


async def test_lock_at_departure_is_rejected(fake_clock) -> None:
    fake_clock.set(datetime(2030, 1, 2, 0, 0, tzinfo=UTC))
    store, broker = FakeSeatLockStore(), FakeBroker()
    repo = FakeRepo(_flight(departure_at=datetime(2030, 1, 2, 0, 0, tzinfo=UTC)))
    use_case = LockSeat(
        repo,
        store,
        broker,
        clock=fake_clock,
        departure_marker=FakeDepartureMarker(repo),
    )  # type: ignore[arg-type]

    with pytest.raises(FlightDepartedError):
        await use_case.execute("f1", "1A", "me")


async def test_lock_remains_available_before_delayed_departure(fake_clock) -> None:
    fake_clock.set(datetime(2030, 1, 2, 6, 44, 59, tzinfo=UTC))
    store, broker = FakeSeatLockStore(), FakeBroker()
    repo = FakeRepo(
        _flight(
            FlightStatus.DELAYED,
            datetime(2030, 1, 2, 6, 0, tzinfo=UTC),
            delay_minutes=45,
        )
    )
    use_case = LockSeat(
        repo, store, broker, clock=fake_clock, departure_marker=FakeDepartureMarker(repo)
    )  # type: ignore[arg-type]

    assert await use_case.execute("f1", "1A", "me") > 0
    fake_clock.set(datetime(2030, 1, 2, 6, 45, tzinfo=UTC))

    with pytest.raises(FlightDepartedError):
        await use_case.execute("f1", "1B", "me")


async def test_release_after_departure_is_a_no_op(fake_clock) -> None:
    fake_clock.set(datetime(2030, 1, 1, 23, 59, tzinfo=UTC))
    store, broker = FakeSeatLockStore(), FakeBroker()
    repo = FakeRepo(_flight())
    marker = FakeDepartureMarker(repo)
    await LockSeat(
        repo, store, broker, clock=fake_clock, departure_marker=marker
    ).execute("f1", "1A", "me")  # type: ignore[arg-type]
    original_events = list(broker.events)
    fake_clock.set(datetime(2030, 1, 2, 0, 0, tzinfo=UTC))
    release = ReleaseSeat(
        repo, store, broker, clock=fake_clock, departure_marker=marker
    )  # type: ignore[arg-type]

    await release.execute("f1", "1A", "me")

    assert not any(event[1] == "seat.released" for event in broker.events[len(original_events) :])


async def test_release_by_non_owner_is_403() -> None:
    store, broker = FakeSeatLockStore(), FakeBroker()
    await _lock_seat(store, broker).execute("f1", "1A", "me")
    release = ReleaseSeat(FakeRepo(_flight()), store, broker)  # type: ignore[arg-type]
    with pytest.raises(NotOwnerError):
        await release.execute("f1", "1A", "other")


async def test_release_owner_publishes_manual() -> None:
    store, broker = FakeSeatLockStore(), FakeBroker()
    await _lock_seat(store, broker).execute("f1", "1A", "me")
    release = ReleaseSeat(FakeRepo(_flight()), store, broker)  # type: ignore[arg-type]
    await release.execute("f1", "1A", "me")
    assert broker.events[-1][1] == "seat.released"
    assert broker.events[-1][2]["reason"] == "manual"
