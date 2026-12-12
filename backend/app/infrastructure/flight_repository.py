"""SQLAlchemy adapter implementing FlightRepository."""

from __future__ import annotations

from datetime import date, datetime, time, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.flights import Flight, FlightStatus
from app.infrastructure.models import FlightModel


class SqlFlightRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def search(
        self, origin: str | None, destination: str | None, day: date | None
    ) -> list[Flight]:
        stmt = select(FlightModel)
        if origin:
            stmt = stmt.where(FlightModel.origin == origin)
        if destination:
            stmt = stmt.where(FlightModel.destination == destination)
        if day:
            start = datetime.combine(day, time.min)
            end = start + timedelta(days=1)
            stmt = stmt.where(FlightModel.departure_at >= start, FlightModel.departure_at < end)
        stmt = stmt.order_by(FlightModel.departure_at)
        result = await self._session.scalars(stmt)
        return [row.to_domain() for row in result]

    async def get(self, flight_id: str) -> Flight | None:
        row = await self._session.get(FlightModel, flight_id)
        return row.to_domain() if row else None

    async def update_status(self, flight_id: str, status: FlightStatus) -> Flight | None:
        row = await self._session.get(FlightModel, flight_id)
        if row is None:
            return None
        row.status = status.value
        await self._session.commit()
        return row.to_domain()

    async def set_status_and_delay(
        self, flight_id: str, status: FlightStatus, delay_minutes: int
    ) -> Flight | None:
        """Admin: set status and delay atomically (one row, one commit)."""
        row = await self._session.get(FlightModel, flight_id)
        if row is None:
            return None
        row.status = status.value
        row.delay_minutes = delay_minutes
        await self._session.commit()
        return row.to_domain()
