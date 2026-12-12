"""Confirm a purchase: verify locks → charge (mock) → persist → publish → auto SOLD_OUT.

Single flow, ordered so the DB is the last line of defense:
1. Flight must exist and be bookable.
2. Every seat must still be locked by the caller (else LOCK_EXPIRED 410).
3. Charge the mock payment gateway (declined → 402).
4. Insert booking + seats in one transaction (unique seat → 409).
5. After commit: mark booked in Redis, clear locks, publish seat.booked per seat,
   and flip the flight to SOLD_OUT when fully booked.
"""

from __future__ import annotations

from uuid import uuid4

from app.application.mark_flight_departed import MarkFlightDeparted
from app.domain.booking_code import random_code
from app.domain.booking_repository import BookingConflict, BookingRepository
from app.domain.bookings import Booking, Passenger
from app.domain.errors import NotFound
from app.domain.flight_bookability import EnsureFlightBookable
from app.domain.flights import FlightStatus
from app.domain.lock_store import LockExpired, SeatLockStore
from app.domain.payments import CardDetails, PaymentDeclined, PaymentGateway
from app.domain.ports import Clock, FlightRepository
from app.domain.seat_errors import (
    InvalidSeatError,
    LockExpiredError,
    PaymentDeclinedError,
    SeatBookedError,
)
from app.domain.seats import is_valid_seat
from app.infrastructure.clock import SystemClock
from app.infrastructure.redis_broker import RedisEventBroker

MAX_CODE_ATTEMPTS = 5


class ConfirmBooking:
    def __init__(
        self,
        flights: FlightRepository,
        bookings: BookingRepository,
        locks: SeatLockStore,
        payments: PaymentGateway,
        broker: RedisEventBroker,
        clock: Clock | None = None,
    ) -> None:
        self._flights = flights
        self._bookings = bookings
        self._locks = locks
        self._payments = payments
        self._broker = broker
        self._clock = clock or SystemClock()
        self._bookability = EnsureFlightBookable(
            self._clock, MarkFlightDeparted(flights, broker)
        )

    async def execute(
        self,
        *,
        flight_id: str,
        seats: list[str],
        passenger: Passenger,
        card: CardDetails,
        session_id: str,
    ) -> Booking:
        flight = await self._flights.get(flight_id)
        if flight is None:
            raise NotFound("Vuelo no encontrado")
        flight = await self._bookability.execute(flight)
        if not seats or any(
            not is_valid_seat(flight.seat_rows, flight.seat_cols, s) for s in seats
        ):
            raise InvalidSeatError("Asiento inválido")

        await self._assert_locked(flight_id, seats, session_id)
        total = flight.price * len(seats)
        try:
            await self._payments.charge(card, total)
        except PaymentDeclined as exc:
            raise PaymentDeclinedError(str(exc) or "Pago rechazado") from None

        booking = await self._persist(flight_id, seats, passenger, total)
        await self._finalize(flight_id, seats)
        await self._maybe_sold_out(flight_id, flight.total_seats)
        return booking

    async def _assert_locked(self, flight_id: str, seats: list[str], session_id: str) -> None:
        try:
            await self._locks.assert_owned(flight_id, seats, session_id)
        except LockExpired:
            raise LockExpiredError("El bloqueo de asiento expiró") from None

    async def _persist(
        self, flight_id: str, seats: list[str], passenger: Passenger, total: int
    ) -> Booking:
        for _ in range(MAX_CODE_ATTEMPTS):
            code = random_code()
            if await self._bookings.code_exists(code):
                continue
            try:
                return await self._bookings.create(
                    booking_id=str(uuid4()),
                    code=code,
                    flight_id=flight_id,
                    seats=seats,
                    passenger=passenger,
                    total=total,
                    created_at=self._clock.now(),
                )
            except BookingConflict:
                raise SeatBookedError("El asiento ya está reservado") from None
        raise SeatBookedError("No se pudo generar un código único")

    async def _finalize(self, flight_id: str, seats: list[str]) -> None:
        await self._locks.book(flight_id, seats)
        for seat in seats:
            await self._broker.publish(flight_id, "seat.booked", {"seat": seat})

    async def _maybe_sold_out(self, flight_id: str, total_seats: int) -> None:
        booked = await self._bookings.booked_seats(flight_id)
        if len(booked) >= total_seats:
            await self._flights.update_status(flight_id, FlightStatus.SOLD_OUT)
            await self._broker.publish_global(
                "flight.updated", {"id": flight_id, "status": FlightStatus.SOLD_OUT.value}
            )
