"""Rebuild `flight:{id}:booked` from the database on startup (Redis is a cache)."""

from __future__ import annotations

from sqlalchemy import select

from app.domain.lock_store import SeatLockStore
from app.infrastructure.db import session_factory
from app.infrastructure.models import BookingSeatModel, FlightModel


class BookedSetRebuilder:
    def __init__(self, locks: SeatLockStore) -> None:
        self._locks = locks

    async def rebuild_all(self) -> int:
        """Returns the number of flights whose booked set was refreshed."""
        async with session_factory()() as session:
            flight_ids = list(await session.scalars(select(FlightModel.id)))
            for flight_id in flight_ids:
                seats = list(
                    await session.scalars(
                        select(BookingSeatModel.seat_number).where(
                            BookingSeatModel.flight_id == flight_id
                        )
                    )
                )
                await self._locks.rebuild_booked(flight_id, seats)
        return len(flight_ids)
