"""Session-scoped adapters: open a short-lived session per operation.

Long-running collaborators (the demand simulator) must NOT hold one session for hours;
these wrappers bind `SqlFlightRepository` / `SqlBookingRepository` to a fresh session on
every call, so the simulator behaves like any other request.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy.ext.asyncio import async_sessionmaker

from app.domain.bookings import Booking, Passenger
from app.domain.flights import Flight, FlightStatus
from app.infrastructure.booking_repository import SqlBookingRepository
from app.infrastructure.db import session_factory
from app.infrastructure.flight_repository import SqlFlightRepository


class SessionScopedFlights:
    def __init__(self, factory: async_sessionmaker[Any] | None = None) -> None:
        self._factory = factory or session_factory()

    async def get(self, flight_id: str) -> Flight | None:
        async with self._factory() as session:
            return await SqlFlightRepository(session).get(flight_id)

    async def search(self, *args: Any) -> list[Flight]:
        async with self._factory() as session:
            return await SqlFlightRepository(session).search(*args)

    async def search_history(
        self,
        origin: str | None,
        destination: str | None,
        day: Any,
        offset: int,
        limit: int,
    ) -> tuple[list[Flight], int]:
        async with self._factory() as session:
            return await SqlFlightRepository(session).search_history(
                origin, destination, day, offset, limit
            )

    async def departure_candidates(self, now: datetime) -> list[Flight]:
        async with self._factory() as session:
            return await SqlFlightRepository(session).departure_candidates(now)

    async def update_status(self, flight_id: str, status: FlightStatus) -> Flight | None:
        async with self._factory() as session:
            return await SqlFlightRepository(session).update_status(flight_id, status)

    async def mark_departed_if_active(
        self, flight_id: str, departure_at: datetime, delay_minutes: int
    ) -> Flight | None:
        async with self._factory() as session:
            return await SqlFlightRepository(session).mark_departed_if_active(
                flight_id, departure_at, delay_minutes
            )

    async def set_status_and_delay(
        self, flight_id: str, status: FlightStatus, delay_minutes: int
    ) -> Flight | None:
        async with self._factory() as session:
            return await SqlFlightRepository(session).set_status_and_delay(
                flight_id, status, delay_minutes
            )


class SessionScopedBookings:
    def __init__(self, factory: async_sessionmaker[Any] | None = None) -> None:
        self._factory = factory or session_factory()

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
        async with self._factory() as session:
            return await SqlBookingRepository(session).create(
                booking_id=booking_id,
                code=code,
                flight_id=flight_id,
                seats=seats,
                passenger=passenger,
                total=total,
                created_at=created_at,
                source=source,
            )

    async def get_by_code(self, code: str) -> Booking | None:
        async with self._factory() as session:
            return await SqlBookingRepository(session).get_by_code(code)

    async def code_exists(self, code: str) -> bool:
        async with self._factory() as session:
            return await SqlBookingRepository(session).code_exists(code)

    async def booked_seats(self, flight_id: str) -> list[str]:
        async with self._factory() as session:
            return await SqlBookingRepository(session).booked_seats(flight_id)

    async def count_all(self) -> int:
        async with self._factory() as session:
            return await SqlBookingRepository(session).count_all()

    async def delete_for_flight(self, flight_id: str) -> int:
        async with self._factory() as session:
            return await SqlBookingRepository(session).delete_for_flight(flight_id)
