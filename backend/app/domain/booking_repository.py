"""Booking repository port."""

from __future__ import annotations

from datetime import datetime
from typing import Protocol

from app.domain.bookings import Booking, Passenger


class BookingConflict(Exception):
    """Raised when the DB unique constraint rejects a seat (last line of defense)."""


class BookingRepository(Protocol):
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
        """Insert booking + seats atomically. Raises BookingConflict on duplicate seat."""
        ...

    async def get_by_code(self, code: str) -> Booking | None: ...

    async def code_exists(self, code: str) -> bool: ...

    async def booked_seats(self, flight_id: str) -> list[str]: ...

    async def count_all(self) -> int: ...

    async def delete_for_flight(self, flight_id: str) -> int:
        """Admin reset: delete the flight's bookings and seats. Returns bookings deleted."""
        ...
