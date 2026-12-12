"""Booked-seat provider: reads the DB truth for a flight (used by snapshots/occupancy)."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.infrastructure.models import BookingSeatModel


class SqlBookedSeatsProvider:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def __call__(self, flight_id: str) -> list[str]:
        rows = await self._session.scalars(
            select(BookingSeatModel.seat_number).where(BookingSeatModel.flight_id == flight_id)
        )
        return list(rows)
