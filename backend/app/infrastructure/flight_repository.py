"""SQLAlchemy adapter implementing FlightRepository."""

from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.flights import Flight, FlightStatus
from app.domain.time import bogota_day_range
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
            start, end = bogota_day_range(day)
            stmt = stmt.where(FlightModel.departure_at >= start, FlightModel.departure_at < end)
        stmt = stmt.order_by(FlightModel.departure_at)
        result = await self._session.scalars(stmt)
        return [row.to_domain() for row in result]

    async def get(self, flight_id: str) -> Flight | None:
        row = await self._session.get(FlightModel, flight_id, populate_existing=True)
        return row.to_domain() if row else None

    async def departure_candidates(self, now: datetime) -> list[Flight]:
        stmt = (
            select(FlightModel)
            .where(
                FlightModel.status.in_(
                    [
                        FlightStatus.SCHEDULED.value,
                        FlightStatus.DELAYED.value,
                        FlightStatus.SOLD_OUT.value,
                    ]
                ),
                FlightModel.departure_at <= now,
            )
            .order_by(FlightModel.departure_at)
        )
        result = await self._session.scalars(stmt)
        return [row.to_domain() for row in result]

    async def update_status(self, flight_id: str, status: FlightStatus) -> Flight | None:
        row = await self._session.get(FlightModel, flight_id)
        if row is None:
            return None
        row.status = status.value
        await self._session.commit()
        return row.to_domain()

    async def mark_departed_if_active(
        self, flight_id: str, departure_at: datetime, delay_minutes: int
    ) -> Flight | None:
        stmt = (
            update(FlightModel)
            .where(
                FlightModel.id == flight_id,
                FlightModel.departure_at == departure_at,
                FlightModel.delay_minutes == delay_minutes,
                FlightModel.status.in_(
                    [
                        FlightStatus.SCHEDULED.value,
                        FlightStatus.DELAYED.value,
                        FlightStatus.SOLD_OUT.value,
                    ]
                ),
            )
            .values(status=FlightStatus.DEPARTED.value)
            .returning(FlightModel)
        )
        result = await self._session.execute(stmt)
        row = result.scalar_one_or_none()
        await self._session.commit()
        return row.to_domain() if row is not None else None

    async def set_status_and_delay(
        self, flight_id: str, status: FlightStatus, delay_minutes: int
    ) -> Flight | None:
        """Admin status update; only the reschedule operation can leave DEPARTED."""
        stmt = update(FlightModel).where(FlightModel.id == flight_id)
        if status is not FlightStatus.DEPARTED:
            stmt = stmt.where(FlightModel.status != FlightStatus.DEPARTED.value)
        result = await self._session.execute(
            stmt.values(status=status.value, delay_minutes=delay_minutes).returning(FlightModel)
        )
        row = result.scalar_one_or_none()
        await self._session.commit()
        return row.to_domain() if row is not None else None

    async def reschedule(self, flight_id: str, departure_at: datetime) -> Flight | None:
        stmt = (
            update(FlightModel)
            .where(FlightModel.id == flight_id)
            .values(
                departure_at=departure_at,
                delay_minutes=0,
                status=FlightStatus.SCHEDULED.value,
            )
            .returning(FlightModel)
        )
        result = await self._session.execute(stmt)
        row = result.scalar_one_or_none()
        await self._session.commit()
        return row.to_domain() if row is not None else None
