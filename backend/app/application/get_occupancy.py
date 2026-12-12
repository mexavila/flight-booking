"""Compute live occupancy: available / locked / booked / total for a flight."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Protocol

from app.domain.errors import NotFound
from app.domain.lock_store import SeatLockStore
from app.domain.ports import FlightRepository


class BookedProvider(Protocol):
    async def __call__(self, flight_id: str) -> list[str]: ...


@dataclass(frozen=True)
class Occupancy:
    available: int
    locked: int
    booked: int
    total: int


async def compute_occupancy(
    flight_id: str,
    total: int,
    locks: SeatLockStore,
    booked_provider: BookedProvider,
) -> Occupancy:
    now_ms = int(datetime.now(UTC).timestamp() * 1000)
    booked = set(await booked_provider(flight_id))
    active = await locks.active_locks(flight_id, now_ms)
    locked = len({lock.seat for lock in active} - booked)
    booked_count = len(booked)
    available = max(total - locked - booked_count, 0)
    return Occupancy(available=available, locked=locked, booked=booked_count, total=total)


class GetOccupancy:
    def __init__(
        self,
        flights: FlightRepository,
        locks: SeatLockStore,
        booked_seats: BookedProvider,
    ) -> None:
        self._flights = flights
        self._locks = locks
        self._booked = booked_seats

    async def execute(self, flight_id: str) -> Occupancy:
        flight = await self._flights.get(flight_id)
        if flight is None:
            raise NotFound("Vuelo no encontrado")
        return await compute_occupancy(flight.id, flight.total_seats, self._locks, self._booked)
