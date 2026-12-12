"""P7.6 — demand simulation: start/stop/list, modes, auto-stop at sold out, shutdown.

Uses the MIN interval (200 ms) and polls with a timeout — never a fixed sleep.
"""

from __future__ import annotations

import asyncio
import random
import time
from datetime import UTC, datetime

import pytest

from app.application.admin.selector import SeatSelector
from app.application.admin.simulate import (
    DemandSimulator,
    SimulationRequest,
    _clamp_interval,
)
from app.application.admin.use_cases import AdminResult
from app.domain.flights import Flight, FlightStatus

FLIGHT = "f1"


def _flight(rows: int = 2, cols: str = "ABCD") -> Flight:
    return Flight(
        id=FLIGHT,
        origin="BOG",
        destination="MDE",
        departure_at=datetime(2026, 1, 3, 6, 0, tzinfo=UTC),
        price=100,
        status=FlightStatus.SCHEDULED,
        seat_rows=rows,
        seat_cols=cols,
    )


class Repo:
    def __init__(self, flight: Flight | None = None) -> None:
        self.flight = flight or _flight()

    async def search(self, *_a: object) -> list[Flight]:
        return [self.flight]

    async def get(self, _id: str) -> Flight | None:
        return self.flight

    async def update_status(self, _id: str, status: FlightStatus) -> Flight | None:
        self.flight = self.flight.with_status(status)
        return self.flight

    async def set_status_and_delay(self, _id: str, status: FlightStatus, d: int) -> Flight:
        self.flight = self.flight.with_status(status, d)
        return self.flight


class Action:
    """Records calls; `left` seats are consumed until the flight is sold out."""

    def __init__(self, left: int) -> None:
        self.left = left
        self.calls = 0

    async def execute(self, *_a: object, **_k: object) -> AdminResult:
        self.calls += 1
        if self.left <= 0:
            return AdminResult(requested=1, applied=[])
        self.left -= 1
        return AdminResult(requested=1, applied=[f"seat-{self.left}"])


async def _wait_for(predicate, timeout: float = 3.0) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return
        await asyncio.sleep(0.01)
    raise AssertionError("condition not met within timeout")


async def test_start_returns_info_and_registers() -> None:
    sim = DemandSimulator(Repo(), Action(10), Action(10))  # type: ignore[arg-type]
    info = await sim.start(SimulationRequest(FLIGHT, "mixed", 200))  # type: ignore[arg-type]
    try:
        assert info.flight_id == FLIGHT
        assert info.mode == "mixed"
        assert info.interval_ms == 200
        assert sim.is_running(FLIGHT) is True
        assert [i.flight_id for i in sim.list()] == [FLIGHT]
        assert info.as_dict()["started_at"] == info.started_at
    finally:
        await sim.stop_all()
    assert sim.is_running(FLIGHT) is False


async def test_start_twice_keeps_one_simulation() -> None:
    sim = DemandSimulator(Repo(), Action(100), Action(100))  # type: ignore[arg-type]
    first = await sim.start(SimulationRequest(FLIGHT, "book", 200))  # type: ignore[arg-type]
    second = await sim.start(SimulationRequest(FLIGHT, "lock", 500))  # type: ignore[arg-type]
    try:
        assert first == second
        assert len(sim.list()) == 1
    finally:
        await sim.stop_all()


async def test_book_mode_books_until_sold_out() -> None:
    book = Action(left=2)
    sim = DemandSimulator(Repo(), book, Action(0))  # type: ignore[arg-type]
    await sim.start(SimulationRequest(FLIGHT, "book", 200))  # type: ignore[arg-type]
    await _wait_for(lambda: not sim.is_running(FLIGHT))
    assert book.calls == 3  # 2 filled + 1 that found nothing (auto-stop)


async def test_lock_mode_locks() -> None:
    lock = Action(left=100)
    book = Action(left=100)
    sim = DemandSimulator(Repo(), book, lock)  # type: ignore[arg-type]
    await sim.start(SimulationRequest(FLIGHT, "lock", 200))  # type: ignore[arg-type]
    try:
        await _wait_for(lambda: lock.calls >= 2)
        assert book.calls == 0
    finally:
        await sim.stop_all()


async def test_mixed_mode_uses_both_actions() -> None:
    book, lock = Action(left=200), Action(left=200)
    sim = DemandSimulator(Repo(), book, lock, rng=random.Random(7))  # type: ignore[arg-type]
    await sim.start(SimulationRequest(FLIGHT, "mixed", 200))  # type: ignore[arg-type]
    try:
        await _wait_for(lambda: book.calls + lock.calls >= 6)
        assert book.calls > 0 and lock.calls > 0
    finally:
        await sim.stop_all()


async def test_auto_stops_when_flight_is_sold_out() -> None:
    repo = Repo(_flight())
    repo.flight = repo.flight.with_status(FlightStatus.SOLD_OUT)
    book = Action(left=10)
    sim = DemandSimulator(repo, book, Action(10))  # type: ignore[arg-type]
    await sim.start(SimulationRequest(FLIGHT, "book", 200))  # type: ignore[arg-type]
    await _wait_for(lambda: not sim.is_running(FLIGHT))
    assert book.calls == 0


async def test_stop_cancels_the_task() -> None:
    lock = Action(left=1000)
    sim = DemandSimulator(Repo(), Action(1000), lock)  # type: ignore[arg-type]
    await sim.start(SimulationRequest(FLIGHT, "lock", 200))  # type: ignore[arg-type]
    await _wait_for(lambda: lock.calls >= 1)
    assert await sim.stop(FLIGHT) is True
    calls_at_stop = lock.calls
    await asyncio.sleep(0.35)
    assert lock.calls == calls_at_stop  # no further ticks after stop


async def test_stop_unknown_flight_returns_false() -> None:
    sim = DemandSimulator(Repo(), Action(1), Action(1))  # type: ignore[arg-type]
    assert await sim.stop("nope") is False


async def test_start_unknown_flight_raises() -> None:
    from app.domain.errors import NotFound

    repo = Repo()
    repo.flight = None  # type: ignore[assignment]
    sim = DemandSimulator(repo, Action(1), Action(1))  # type: ignore[arg-type]
    with pytest.raises(NotFound):
        await sim.start(SimulationRequest("nope", "book", 200))  # type: ignore[arg-type]


async def test_stop_all_cleans_up() -> None:
    sim = DemandSimulator(Repo(), Action(1000), Action(1000))  # type: ignore[arg-type]
    await sim.start(SimulationRequest(FLIGHT, "book", 200))  # type: ignore[arg-type]
    await sim.stop_all()
    assert sim.list() == []


@pytest.mark.parametrize(
    ("given", "expected"), [(50, 200), (200, 200), (5000, 5000), (99999, 10_000)]
)
def test_interval_is_clamped(given: int, expected: int) -> None:
    assert _clamp_interval(given) == expected


async def test_selector_used_by_ticks_is_random_single() -> None:
    """The simulator must ask for exactly one random seat per tick."""
    seen: list[SeatSelector] = []

    class Spy(Action):
        async def execute(self, *_a: object, **k: object) -> AdminResult:
            seen.append(k.get("selector") or _a[1])  # type: ignore[assignment]
            return await super().execute()

    sim = DemandSimulator(Repo(), Spy(left=100), Action(0))  # type: ignore[arg-type]
    await sim.start(SimulationRequest(FLIGHT, "book", 200))  # type: ignore[arg-type]
    try:
        await _wait_for(lambda: len(seen) >= 2)
    finally:
        await sim.stop_all()
    assert all(s.count == 1 and s.pick == "random" for s in seen)
