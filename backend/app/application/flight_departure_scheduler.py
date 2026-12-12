"""Poll due flights and mark departures; startup pass catches up after restarts."""

from __future__ import annotations

import asyncio
import contextlib
import logging

from app.domain.ports import Clock, FlightDepartureMarker, FlightRepository
from app.infrastructure.clock import SystemClock

logger = logging.getLogger(__name__)


class FlightDepartureScheduler:
    def __init__(
        self,
        flights: FlightRepository,
        departure_marker: FlightDepartureMarker,
        interval_ms: int,
        clock: Clock | None = None,
    ) -> None:
        if interval_ms <= 0:
            raise ValueError("interval_ms must be positive")
        self._flights = flights
        self._departure_marker = departure_marker
        self._interval = interval_ms / 1000
        self._clock = clock or SystemClock()
        self._task: asyncio.Task[None] | None = None

    async def start(self) -> None:
        if self._task is not None:
            return
        await self.run_once()
        self._task = asyncio.create_task(self._run())

    async def stop(self) -> None:
        if self._task is None:
            return
        self._task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await self._task
        self._task = None

    async def run_once(self) -> None:
        now = self._clock.now()
        for flight in await self._flights.departure_candidates(now):
            if flight.is_departed(now):
                await self._departure_marker.execute(flight)

    async def _run(self) -> None:
        while True:
            await asyncio.sleep(self._interval)
            try:
                await self.run_once()
            except Exception:
                logger.exception("flight departure scheduler pass failed")
