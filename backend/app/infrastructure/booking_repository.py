"""SQLAlchemy adapter for BookingRepository (one transaction per booking)."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.booking_repository import BookingConflict
from app.domain.bookings import Booking, Passenger
from app.infrastructure.models import BookingModel, BookingSeatModel


class SqlBookingRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def create(
        self,
        *,
        booking_id: str,
        code: str,
        flight_id: str,
        seats: list[str],
        passenger: Passenger,
        total: int,
        created_at: datetime,
        source: str = "web",
    ) -> Booking:
        booking = BookingModel(
            id=booking_id,
            code=code,
            flight_id=flight_id,
            passenger_name=passenger.name,
            passenger_email=passenger.email,
            total=total,
            source=source,
            created_at=created_at,
        )
        self._session.add(booking)
        for seat in seats:
            self._session.add(
                BookingSeatModel(booking_id=booking_id, flight_id=flight_id, seat_number=seat)
            )
        try:
            await self._session.commit()
        except IntegrityError as exc:
            await self._session.rollback()
            raise BookingConflict("El asiento ya está reservado") from exc
        return Booking(
            id=booking_id,
            code=code,
            flight_id=flight_id,
            seats=seats,
            passenger=passenger,
            total=total,
            created_at=created_at,
        )

    async def get_by_code(self, code: str) -> Booking | None:
        row = await self._session.scalar(select(BookingModel).where(BookingModel.code == code))
        if row is None:
            return None
        seat_rows = await self._session.scalars(
            select(BookingSeatModel.seat_number).where(BookingSeatModel.booking_id == row.id)
        )
        return Booking(
            id=row.id,
            code=row.code,
            flight_id=row.flight_id,
            seats=list(seat_rows),
            passenger=Passenger(name=row.passenger_name, email=row.passenger_email),
            total=row.total,
            created_at=row.created_at,
        )

    async def code_exists(self, code: str) -> bool:
        existing = await self._session.scalar(
            select(BookingModel.id).where(BookingModel.code == code)
        )
        return existing is not None

    async def booked_seats(self, flight_id: str) -> list[str]:
        rows = await self._session.scalars(
            select(BookingSeatModel.seat_number).where(BookingSeatModel.flight_id == flight_id)
        )
        return list(rows)

    async def count_all(self) -> int:
        return int(await self._session.scalar(select(func.count()).select_from(BookingModel)) or 0)

    async def delete_for_flight(self, flight_id: str) -> int:
        """Delete the flight's booking_seats and bookings (admin reset). One transaction."""
        booking_ids = list(
            await self._session.scalars(
                select(BookingModel.id).where(BookingModel.flight_id == flight_id)
            )
        )
        await self._session.execute(
            delete(BookingSeatModel).where(BookingSeatModel.flight_id == flight_id)
        )
        if booking_ids:
            await self._session.execute(
                delete(BookingModel).where(BookingModel.id.in_(booking_ids))
            )
        await self._session.commit()
        return len(booking_ids)
