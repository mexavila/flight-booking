"""Coalescing publisher for `flight.occupancy`: at most one message per window.

A burst of seat events (e.g. 20 locks in 40 ms) collapses into a small number of
occupancy messages, and the final message always reflects the latest state.
"""

from __future__ import annotations

import asyncio
import contextlib
from typing import Protocol

from app.application.get_occupancy import Occupancy, compute_occupancy
from app.domain.lock_store import SeatLockStore
from app.infrastructure.redis_broker import RedisEventBroker


class BookedProvider(Protocol):
    async def __call__(self, flight_id: str) -> list[str]: ...


class TotalProvider(Protocol):
    async def __call__(self, flight_id: str) -> int: ...


class OccupancyPublisher:
    def __init__(
        self,
        locks: SeatLockStore,
        broker: RedisEventBroker,
        booked: BookedProvider,
        total_for: TotalProvider,
        coalesce_ms: int,
    ) -> None:
        self._locks = locks
        self._broker = broker
        self._booked = booked
        self._total_for = total_for
        self._delay = coalesce_ms / 1000
        self._pending: dict[str, asyncio.Task[None]] = {}

    def schedule(self, flight_id: str) -> None:
        """Request an occupancy broadcast; collapses within the coalesce window."""
        if flight_id in self._pending:
            return  # a flush is already scheduled: it will read the latest state
        self._pending[flight_id] = asyncio.create_task(self._flush(flight_id))

    async def _flush(self, flight_id: str) -> None:
        try:
            await asyncio.sleep(self._delay)
            total = await self._total_for(flight_id)
            occupancy = await compute_occupancy(flight_id, total, self._locks, self._booked)
            await self._broker.publish(flight_id, "flight.occupancy", _payload(occupancy))
        finally:
            self._pending.pop(flight_id, None)

    async def drain(self) -> None:
        """Wait for pending flushes (used by shutdown and tests)."""
        tasks = list(self._pending.values())
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)

    async def aclose(self) -> None:
        for task in list(self._pending.values()):
            task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await task
        self._pending.clear()


def _payload(occupancy: Occupancy) -> dict[str, object]:
    return {
        "available": occupancy.available,
        "locked": occupancy.locked,
        "booked": occupancy.booked,
        "total": occupancy.total,
    }
