"""Unit tests for GetSeatMap snapshot composition."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from app.application.get_seat_map import GetSeatMap
from app.domain.errors import NotFound
from app.domain.flights import Flight, FlightStatus
from app.domain.seats import SeatState
from tests.backend.unit.locks.fake_store import FakeSeatLockStore


class FakeRepo:
    def __init__(self, flight: Flight | None) -> None:
        self._flight = flight

    async def search(self, *_a: object) -> list[Flight]:
        return []

    async def get(self, _id: str) -> Flight | None:
        return self._flight

    async def update_status(self, _id: str, _status: FlightStatus) -> Flight | None:
        return None


def _flight(rows: int = 2, cols: str = "ABC") -> Flight:
    return Flight(
        id="f1",
        origin="BOG",
        destination="MDE",
        departure_at=datetime(2026, 1, 2, tzinfo=UTC),
        price=100,
        status=FlightStatus.SCHEDULED,
        seat_rows=rows,
        seat_cols=cols,
    )


def _fixed_seq(seq: int):
    async def _seq(_flight_id: str) -> int:
        return seq

    return _seq


def _booked(seats: list[str]):
    async def _provider(_flight_id: str) -> list[str]:
        return seats

    return _provider


async def test_snapshot_marks_booked_and_locked_and_mine() -> None:
    store = FakeSeatLockStore()
    now_ms = int(datetime.now(UTC).timestamp() * 1000)
    await store.lock("f1", "1B", "me", 10000, now_ms)
    await store.lock("f1", "1C", "other", 10000, now_ms)
    use_case = GetSeatMap(FakeRepo(_flight()), store, _booked(["2A"]), _fixed_seq(7))  # type: ignore[arg-type]
    snap = await use_case.execute("f1", "me")

    by_seat = {s.seat: s for s in snap.seats}
    assert by_seat["2A"].state is SeatState.BOOKED
    assert by_seat["1B"].state is SeatState.LOCKED and by_seat["1B"].mine is True
    assert by_seat["1C"].state is SeatState.LOCKED and by_seat["1C"].mine is False
    assert by_seat["1A"].state is SeatState.AVAILABLE
    assert (snap.available, snap.locked, snap.booked, snap.total) == (3, 2, 1, 6)
    assert snap.seq == 7


async def test_snapshot_unknown_flight_raises() -> None:
    use_case = GetSeatMap(
        FakeRepo(None), FakeSeatLockStore(), _booked([]), _fixed_seq(0)  # type: ignore[arg-type]
    )
    with pytest.raises(NotFound):
        await use_case.execute("nope", "me")
