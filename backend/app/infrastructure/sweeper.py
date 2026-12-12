"""Background sweeper: expires stale seat locks and publishes `seat.released(expired)`.

Redis TTL keys vanish on their own; the ZSET index keeps the seat listed until the
sweeper removes it, so clients are notified exactly once per expiry.
"""

from __future__ import annotations

import asyncio
import contextlib
from datetime import UTC, datetime
from typing import Protocol

from sqlalchemy import select

from app.domain.lock_store import SeatLockStore
from app.infrastructure.db import session_factory
from app.infrastructure.models import FlightModel
from app.infrastructure.redis_broker import RedisEventBroker


def epoch_ms() -> int:
    return int(datetime.now(UTC).timestamp() * 1000)


class ClockFn(Protocol):
    def __call__(self) -> int: ...


class FlightIdsProvider(Protocol):
    async def __call__(self) -> list[str]: ...


class SqlFlightIdsProvider(FlightIdsProvider):
    async def __call__(self) -> list[str]:
        async with session_factory()() as session:
            rows = await session.scalars(select(FlightModel.id))
            return list(rows)


class LockSweeper:
    def __init__(
        self,
        locks: SeatLockStore,
        broker: RedisEventBroker,
        interval_ms: int,
        flight_ids_provider: FlightIdsProvider,
        clock: ClockFn | None = None,
    ) -> None:
        self._locks = locks
        self._broker = broker
        self._interval = interval_ms / 1000
        self._flight_ids = flight_ids_provider
        self._clock = clock or epoch_ms
        self._task: asyncio.Task[None] | None = None

    async def start(self) -> None:
        if self._task is None:
            self._task = asyncio.create_task(self._run())

    async def stop(self) -> None:
        if self._task is not None:
            self._task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._task
            self._task = None

    async def _run(self) -> None:
        while True:
            try:
                await self.sweep_once()
            except Exception:  # noqa: BLE001  (a background loop must never die)
                pass
            await asyncio.sleep(self._interval)

    async def sweep_once(self) -> list[str]:
        """Release every expired lock; returns the seats released this pass."""
        current = self._clock()
        released: list[str] = []
        for flight_id in await self._flight_ids():
            for seat in await self._locks.expired_locks(flight_id, current):
                # The TTL key is already gone; clear the index and notify once.
                await self._locks.clear_lock_index(flight_id, seat)
                await self._broker.publish(
                    flight_id, "seat.released", {"seat": seat, "reason": "expired"}
                )
                released.append(seat)
        return released
