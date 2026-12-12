"""Get a booking by its code (ticket view)."""

from __future__ import annotations

from app.domain.booking_repository import BookingRepository
from app.domain.bookings import Booking
from app.domain.errors import NotFound


class GetBooking:
    def __init__(self, bookings: BookingRepository) -> None:
        self._bookings = bookings

    async def execute(self, code: str) -> Booking:
        booking = await self._bookings.get_by_code(code)
        if booking is None:
            raise NotFound("Reserva no encontrada")
        return booking
