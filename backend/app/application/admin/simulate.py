"""In-memory demand simulation per flight (Phase 7 test tool).

Modes:
- `book`  → books one random available seat per tick.
- `lock`  → locks one random available seat per tick (expires on its own).
- `mixed` → locks, and ~50% of the locks get booked before they expire.

Limits (documented in `docs/scaling.md`): the registry is **per API instance**, so a
multi-worker deployment runs one simulator per worker unless a Redis leader/flag is added.
A simulation auto-stops when the flight sells out, on `stop`, and on app shutdown.
"""

from __future__ import annotations

import asyncio
import contextlib
import random
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Literal

from app.application.admin.selector import SeatSelector
from app.application.admin.use_cases import AdminBookSeats, AdminLockSeats
from app.domain.errors import NotFound
from app.domain.flights import FlightStatus
from app.domain.ports import FlightRepository
from app.domain.seat_errors import FlightDepartedError

Mode = Literal["book", "lock", "mixed"]
MIN_INTERVAL_MS = 200
MAX_INTERVAL_MS = 10_000


@dataclass(frozen=True)
class SimulationRequest:
    flight_id: str
    mode: Mode
    interval_ms: int


@dataclass(frozen=True)
class SimulationInfo:
    flight_id: str
    mode: Mode
    interval_ms: int
    started_at: str

    def as_dict(self) -> dict[str, object]:
        return {
            "flight_id": self.flight_id,
            "mode": self.mode,
            "interval_ms": self.interval_ms,
            "started_at": self.started_at,
        }


class _Running:
    def __init__(self, info: SimulationInfo, task: asyncio.Task[None]) -> None:
        self.info = info
        self.task = task


class DemandSimulator:
    """Start/stop/list background simulations (one per flight)."""

    def __init__(
        self,
        flights: FlightRepository,
        book: AdminBookSeats,
        lock: AdminLockSeats,
        rng: random.Random | None = None,
    ) -> None:
        self._flights = flights
        self._book = book
        self._lock = lock
        self._rng = rng or random.Random()
        self._running: dict[str, _Running] = {}

    def is_running(self, flight_id: str) -> bool:
        return flight_id in self._running

    def list(self) -> list[SimulationInfo]:
        return [r.info for r in self._running.values()]

    async def start(self, request: SimulationRequest) -> SimulationInfo:
        if request.flight_id in self._running:
            return self._running[request.flight_id].info
        flight = await self._flights.get(request.flight_id)
        if flight is None:
            raise NotFound("Vuelo no encontrado")
        info = SimulationInfo(
            flight_id=request.flight_id,
            mode=request.mode,
            interval_ms=_clamp_interval(request.interval_ms),
            started_at=datetime.now(UTC).isoformat(),
        )
        task = asyncio.create_task(self._run(info))
        self._running[request.flight_id] = _Running(info, task)
        return info

    async def stop(self, flight_id: str) -> bool:
        running = self._running.pop(flight_id, None)
        if running is None:
            return False
        running.task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await running.task
        return True

    async def stop_all(self) -> None:
        for flight_id in list(self._running):
            await self.stop(flight_id)

    async def _run(self, info: SimulationInfo) -> None:
        try:
            while True:
                await asyncio.sleep(info.interval_ms / 1000)
                if not await self._tick(info):
                    break
        except FlightDepartedError:
            return
        except asyncio.CancelledError:
            raise
        finally:
            self._running.pop(info.flight_id, None)

    async def _tick(self, info: SimulationInfo) -> bool:
        """One simulation step. Returns False when the simulation should stop."""
        flight = await self._flights.get(info.flight_id)
        if flight is None or flight.status is FlightStatus.SOLD_OUT:
            return False
        if info.mode == "book":
            return await self._book_one(info.flight_id)
        if info.mode == "lock":
            return await self._lock_one(info.flight_id)
        return await self._mixed(info.flight_id)

    async def _book_one(self, flight_id: str) -> bool:
        result = await self._book.execute(flight_id, SeatSelector(count=1, pick="random"))
        return bool(result.applied)

    async def _lock_one(self, flight_id: str) -> bool:
        result = await self._lock.execute(
            flight_id, SeatSelector(count=1, pick="random"), ttl_seconds=30
        )
        return bool(result.applied)

    async def _mixed(self, flight_id: str) -> bool:
        if self._rng.random() < 0.5:
            return await self._book_one(flight_id)
        return await self._lock_one(flight_id)


def _clamp_interval(interval_ms: int) -> int:
    return max(MIN_INTERVAL_MS, min(interval_ms, MAX_INTERVAL_MS))


__all__ = ["DemandSimulator", "SimulationInfo", "SimulationRequest", "Mode"]
