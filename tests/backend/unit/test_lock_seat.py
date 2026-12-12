"""Unit tests for LockSeat / ReleaseSeat with fakes."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from app.application.lock_seat import LockSeat
from app.application.release_seat import ReleaseSeat
from app.domain.flights import Flight, FlightStatus
from app.domain.seat_errors import (
    FlightNotBookableError,
    InvalidSeatError,
    MaxSeatsError,
    NotOwnerError,
    SeatBookedError,
    SeatLockedError,
)
from tests.backend.unit.locks.fake_store import FakeSeatLockStore


def _flight(status: FlightStatus = FlightStatus.SCHEDULED) -> Flight:
    return Flight(
        id="f1",
        origin="BOG",
        destination="MDE",
        departure_at=datetime(2026, 1, 2, tzinfo=UTC),
        price=100,
        status=status,
        seat_rows=2,
        seat_cols="ABC",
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


class FakeBroker:
    def __init__(self) -> None:
        self.events: list[tuple[str, str, dict[str, object]]] = []

    async def publish(self, flight_id: str, event_type: str, payload: dict[str, object]) -> dict:
        self.events.append((flight_id, event_type, payload))
        return {}


def _lock_seat(store: FakeSeatLockStore, broker: FakeBroker, status=FlightStatus.SCHEDULED) -> LockSeat:
    return LockSeat(FakeRepo(_flight(status)), store, broker)  # type: ignore[arg-type]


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
