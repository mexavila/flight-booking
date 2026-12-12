"""Lock a seat for the caller's session (TTL), publishing `seat.locked`.

Rules (see skills/realtime-seat-locking): clicking your own locked seat releases it,
max N seats per session, a lock never overrides a booking, and a cancelled/sold-out
flight cannot be locked.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Protocol

from app.application.mark_flight_departed import MarkFlightDeparted
from app.config import get_settings
from app.domain.errors import NotFound
from app.domain.flight_bookability import EnsureFlightBookable
from app.domain.flights import Flight
from app.domain.lock_store import (
    MaxSeatsReached,
    NotOwner,
    SeatAlreadyBooked,
    SeatAlreadyLocked,
    SeatLockStore,
)
from app.domain.ports import Clock, FlightRepository
from app.domain.seat_errors import (
    InvalidSeatError,
    MaxSeatsError,
    NotOwnerError,
    SeatBookedError,
    SeatLockedError,
)
from app.domain.seats import is_valid_seat
from app.infrastructure.clock import SystemClock
from app.infrastructure.redis_broker import RedisEventBroker


class OccupancyNotifier(Protocol):
    """Requests a coalesced `flight.occupancy` broadcast (optional collaborator)."""

    def schedule(self, flight_id: str) -> None: ...


class LockSeat:
    def __init__(
        self,
        flights: FlightRepository,
        locks: SeatLockStore,
        broker: RedisEventBroker,
        ttl_seconds: int | None = None,
        max_seats: int | None = None,
        occupancy: OccupancyNotifier | None = None,
        clock: Clock | None = None,
    ) -> None:
        self._flights = flights
        self._locks = locks
        self._broker = broker
        self._ttl = ttl_seconds if ttl_seconds is not None else get_settings().lock_ttl_seconds
        self._max = max_seats if max_seats is not None else get_settings().max_seats_per_session
        self._occupancy = occupancy
        self._clock = clock or SystemClock()
        self._bookability = EnsureFlightBookable(
            self._clock, MarkFlightDeparted(flights, broker)
        )

    async def execute(self, flight_id: str, seat: str, session_id: str) -> int:
        flight = await self._require_bookable(flight_id)
        if not is_valid_seat(flight.seat_rows, flight.seat_cols, seat):
            raise InvalidSeatError("Asiento inválido")
        now_ms = int(self._clock.now().timestamp() * 1000)
        already_mine = seat in await self._locks.locked_seats_by_session(
            flight_id, session_id, now_ms
        )
        if already_mine:
            # Toggle off: clicking your own lock releases it.
            await self._release(flight, seat, session_id)
            return 0
        expires = await self._try_lock(flight, seat, session_id, now_ms)
        await self._broker.publish(
            flight.id,
            "seat.locked",
            {"seat": seat, "locked_until": _iso(expires)},
        )
        self._notify(flight.id)
        return expires

    def _notify(self, flight_id: str) -> None:
        if self._occupancy is not None:
            self._occupancy.schedule(flight_id)

    async def _require_bookable(self, flight_id: str) -> Flight:
        flight = await self._flights.get(flight_id)
        if flight is None:
            raise NotFound("Vuelo no encontrado")
        return await self._bookability.execute(flight)

    async def _try_lock(self, flight: Flight, seat: str, session_id: str, now_ms: int) -> int:
        try:
            return await self._locks.lock(
                flight.id, seat, session_id, self._ttl * 1000, now_ms
            )
        except SeatAlreadyBooked:
            raise SeatBookedError("El asiento ya está reservado") from None
        except SeatAlreadyLocked:
            raise SeatLockedError("El asiento ya está bloqueado") from None
        except MaxSeatsReached:
            raise MaxSeatsError("Máximo de asientos bloqueados alcanzado") from None

    async def _release(self, flight: Flight, seat: str, session_id: str) -> None:
        try:
            await self._locks.release(flight.id, seat, session_id)
        except NotOwner:
            raise NotOwnerError("No eres el dueño de este bloqueo") from None
        await self._broker.publish(flight.id, "seat.released", {"seat": seat, "reason": "manual"})
        self._notify(flight.id)


def _iso(ms: int) -> str:
    return datetime.fromtimestamp(ms / 1000, tz=UTC).isoformat()
