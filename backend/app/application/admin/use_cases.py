"""Admin seat actions: book, lock and release — reusing the real ports.

Behaviour (Phase 7 spec):
- Admin ops bypass `FLIGHT_NOT_BOOKABLE`.
- A booked seat is never overridden; a seat locked by a real user is skipped unless
  `force=true` (force steals the lock; that user later gets 409/410 on confirm).
- Partial success is the norm; every applied seat emits one event with increasing `seq`.
- Admin bookings: `source="admin"`, passenger `Reserva de prueba (admin)`, total 0.
- Admin locks: synthetic owner `admin:<uuid>`, no `MAX_SEATS_PER_SESSION`, TTL 5..3600 s.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from uuid import uuid4

from app.application.admin.selector import SeatSelector, SeatSelectorResolver, SeatStatus
from app.domain.booking_code import random_code
from app.domain.booking_repository import BookingConflict, BookingRepository
from app.domain.bookings import Passenger
from app.domain.errors import NotFound
from app.domain.flight_bookability import EnsureFlightBookable
from app.domain.flights import Flight
from app.domain.lock_store import (
    LockError,
    SeatAlreadyBooked,
    SeatAlreadyLocked,
    SeatLockStore,
)
from app.domain.ports import Clock, FlightDepartureMarker, FlightRepository
from app.domain.seats import is_valid_seat
from app.infrastructure.clock import SystemClock
from app.infrastructure.redis_broker import RedisEventBroker

ADMIN_PASSENGER = Passenger(name="Reserva de prueba (admin)", email="admin@example.com")
ADMIN_SOURCE = "admin"
MAX_CODE_ATTEMPTS = 5


@dataclass(frozen=True)
class SkippedSeat:
    seat: str
    reason: str

    def as_dict(self) -> dict[str, str]:
        return {"seat": self.seat, "reason": self.reason}


@dataclass
class AdminResult:
    requested: int
    applied: list[str] = field(default_factory=list)
    skipped: list[SkippedSeat] = field(default_factory=list)
    booking_code: str | None = None

    def as_dict(self) -> dict[str, object]:
        body: dict[str, object] = {
            "requested": self.requested,
            "applied": self.applied,
            "skipped": [s.as_dict() for s in self.skipped],
        }
        if self.booking_code is not None:
            body["booking_code"] = self.booking_code
        return body


def _now_ms(clock: Clock) -> int:
    return int(clock.now().timestamp() * 1000)


class _AdminSeatOperation:
    """Shared plumbing: load flight, classify seats, run a per-seat action."""

    def __init__(
        self,
        flights: FlightRepository,
        locks: SeatLockStore,
        broker: RedisEventBroker,
        resolver: SeatSelectorResolver | None = None,
        clock: Clock | None = None,
        departure_marker: FlightDepartureMarker | None = None,
    ) -> None:
        self._flights = flights
        self._locks = locks
        self._broker = broker
        self._resolver = resolver or SeatSelectorResolver()
        self._clock = clock or SystemClock()
        self._bookability = EnsureFlightBookable(self._clock, departure_marker)

    async def _require_flight(self, flight_id: str) -> Flight:
        flight = await self._flights.get(flight_id)
        if flight is None:
            raise NotFound("Vuelo no encontrado")
        return flight

    async def _require_bookable(self, flight_id: str) -> Flight:
        return await self._bookability.execute(
            await self._require_flight(flight_id), allow_inactive_status=True
        )

    async def _classify(
        self, flight: Flight, selector: SeatSelector, booked: set[str]
    ) -> tuple[SeatStatus, Flight]:
        now = _now_ms(self._clock)
        locked = {info.seat for info in await self._locks.active_locks(flight.id, now)}
        seat_order = [
            f"{row}{col}"
            for row in range(1, flight.seat_rows + 1)
            for col in flight.seat_cols
        ]
        status = self._resolver.resolve(seat_order, booked, locked, selector)
        valid: list[str] = []
        invalid: list[str] = []
        for seat in status.available:
            if is_valid_seat(flight.seat_rows, flight.seat_cols, seat):
                valid.append(seat)
            else:
                invalid.append(seat)
        status = SeatStatus(
            available=valid,
            booked=status.booked + invalid,
            locked_by_other=status.locked_by_other,
        )
        return status, flight


class AdminBookSeats(_AdminSeatOperation):
    def __init__(
        self,
        flights: FlightRepository,
        bookings: BookingRepository,
        locks: SeatLockStore,
        broker: RedisEventBroker,
        resolver: SeatSelectorResolver | None = None,
        clock: Clock | None = None,
        departure_marker: FlightDepartureMarker | None = None,
    ) -> None:
        super().__init__(flights, locks, broker, resolver, clock, departure_marker)
        self._bookings = bookings

    async def execute(
        self, flight_id: str, selector: SeatSelector, force: bool = False
    ) -> AdminResult:
        flight = await self._require_bookable(flight_id)
        booked = set(await self._bookings.booked_seats(flight_id))
        status, _ = await self._classify(flight, selector, booked)
        result = AdminResult(
            requested=len(status.available) + len(status.booked) + len(status.locked_by_other)
        )
        result.skipped.extend(SkippedSeat(s, r) for s, r in status.skipped())
        if force:
            status = SeatStatus(available=status.available + status.locked_by_other)
            result.skipped = [s for s in result.skipped if s.reason != "SEAT_LOCKED_BY_OTHER"]
        await self._book(flight, status.available, result)
        return result

    async def _book(self, flight: Flight, seats: list[str], result: AdminResult) -> None:
        if not seats:
            return
        try:
            code = await self._create_booking(flight.id, seats)
            result.applied.extend(seats)
            result.booking_code = code
        except BookingConflict:
            await self._book_one_by_one(flight.id, seats, result)
            return
        await self._locks.book(flight.id, seats)
        for seat in seats:
            await self._broker.publish(flight.id, "seat.booked", {"seat": seat})
        await self._maybe_sold_out(flight)

    async def _book_one_by_one(
        self, flight_id: str, seats: list[str], result: AdminResult
    ) -> None:
        """Race-safe fallback: the unique constraint rejected the batch; retry one by one."""
        codes: list[str] = []
        for seat in seats:
            try:
                codes.append(await self._create_booking(flight_id, [seat]))
                result.applied.append(seat)
                await self._locks.book(flight_id, [seat])
                await self._broker.publish(flight_id, "seat.booked", {"seat": seat})
            except BookingConflict:
                result.skipped.append(SkippedSeat(seat, "SEAT_BOOKED"))
        if codes:
            result.booking_code = codes[0]

    async def _create_booking(self, flight_id: str, seats: list[str]) -> str:
        for _ in range(MAX_CODE_ATTEMPTS):
            code = random_code()
            if await self._bookings.code_exists(code):
                continue
            await self._bookings.create(
                booking_id=str(uuid4()),
                code=code,
                flight_id=flight_id,
                seats=seats,
                passenger=ADMIN_PASSENGER,
                total=0,
                created_at=self._clock.now(),
                source=ADMIN_SOURCE,
            )
            return code
        raise BookingConflict("No se pudo generar un código único")

    async def _maybe_sold_out(self, flight: Flight) -> None:
        booked = await self._bookings.booked_seats(flight.id)
        if len(booked) < flight.total_seats:
            return
        from app.domain.flights import FlightStatus

        setter = getattr(self._flights, "set_status_and_delay", None)
        if setter is not None:
            await setter(flight.id, FlightStatus.SOLD_OUT, 0)
        else:
            await self._flights.update_status(flight.id, FlightStatus.SOLD_OUT)
        await self._broker.publish_global(
            "flight.updated",
            {
                "id": flight.id,
                "status": FlightStatus.SOLD_OUT.value,
                "delay_minutes": 0,
                "departure_at": flight.effective_departure_at.isoformat(),
            },
        )


class AdminLockSeats(_AdminSeatOperation):
    def __init__(
        self,
        flights: FlightRepository,
        bookings: BookingRepository,
        locks: SeatLockStore,
        broker: RedisEventBroker,
        max_ttl_seconds: int = 3600,
        resolver: SeatSelectorResolver | None = None,
        clock: Clock | None = None,
        departure_marker: FlightDepartureMarker | None = None,
    ) -> None:
        super().__init__(flights, locks, broker, resolver, clock, departure_marker)
        self._bookings = bookings
        self._max_ttl = max_ttl_seconds

    async def execute(
        self, flight_id: str, selector: SeatSelector, ttl_seconds: int, force: bool = False
    ) -> AdminResult:
        flight = await self._require_bookable(flight_id)
        booked = set(await self._bookings.booked_seats(flight_id))
        status, _ = await self._classify(flight, selector, booked)
        result = AdminResult(
            requested=len(status.available) + len(status.booked) + len(status.locked_by_other)
        )
        result.skipped.extend(SkippedSeat(s, r) for s, r in status.skipped())
        ttl_ms = self._ttl_ms(ttl_seconds)
        now = _now_ms(self._clock)

        if force:
            for seat in status.locked_by_other:
                await self._locks.release_any(flight_id, seat)
            status = SeatStatus(available=status.available + status.locked_by_other)
            result.skipped = [s for s in result.skipped if s.reason != "SEAT_LOCKED_BY_OTHER"]

        for seat in status.available:
            await self._lock_one(flight_id, seat, ttl_ms, now, result)
        return result

    def _ttl_ms(self, ttl_seconds: int) -> int:
        bounded = max(5, min(ttl_seconds, self._max_ttl))
        return bounded * 1000

    async def _lock_one(
        self, flight_id: str, seat: str, ttl_ms: int, now_ms: int, result: AdminResult
    ) -> None:
        owner = f"admin:{uuid4()}"
        try:
            expires = await self._locks.lock(flight_id, seat, owner, ttl_ms, now_ms)
        except SeatAlreadyBooked:
            result.skipped.append(SkippedSeat(seat, "SEAT_BOOKED"))
            return
        except SeatAlreadyLocked:
            result.skipped.append(SkippedSeat(seat, "SEAT_LOCKED_BY_OTHER"))
            return
        except LockError:
            result.skipped.append(SkippedSeat(seat, "NO_SEATS_LEFT"))
            return
        result.applied.append(seat)
        await self._broker.publish(
            flight_id,
            "seat.locked",
            {"seat": seat, "locked_until": _iso(expires)},
        )


class AdminReleaseSeats(_AdminSeatOperation):
    def __init__(
        self,
        flights: FlightRepository,
        locks: SeatLockStore,
        broker: RedisEventBroker,
    ) -> None:
        super().__init__(flights, locks, broker)

    async def execute(self, flight_id: str, selector: SeatSelector) -> list[str]:
        flight = await self._require_flight(flight_id)
        now = _now_ms(self._clock)
        active = await self._locks.active_locks(flight.id, now)
        if selector.all or selector.seats is None and not selector.count:
            targets = [info.seat for info in active]
        elif selector.seats is not None:
            targets = list(selector.seats)
        else:
            targets = [info.seat for info in active][: selector.count]
        released: list[str] = []
        for seat in targets:
            if await self._locks.release_any(flight_id, seat):
                released.append(seat)
                await self._broker.publish(
                    flight_id, "seat.released", {"seat": seat, "reason": "forced"}
                )
        return released


def _iso(ms: int) -> str:
    return datetime.fromtimestamp(ms / 1000, tz=UTC).isoformat()
