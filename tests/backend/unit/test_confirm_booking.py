"""Unit tests for ConfirmBooking with fake ports (all branches)."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from app.application.confirm_booking import ConfirmBooking
from app.domain.booking_repository import BookingConflict
from app.domain.bookings import Booking, Passenger
from app.domain.flights import Flight, FlightStatus
from app.domain.lock_store import LockExpired
from app.domain.payments import CardDetails, PaymentDeclined
from app.domain.seat_errors import (
    FlightDepartedError,
    FlightNotBookableError,
    InvalidSeatError,
    LockExpiredError,
    PaymentDeclinedError,
    SeatBookedError,
)

FLIGHT = "f1"
PASSENGER = Passenger(name="Ana", email="ana@example.com")
CARD = CardDetails(number="4111111111111111", expiry="12/30", cvv="123")


def _flight(status: FlightStatus = FlightStatus.SCHEDULED, total: int = 2) -> Flight:
    return Flight(
        id=FLIGHT,
        origin="BOG",
        destination="MDE",
        departure_at=datetime(2030, 1, 3, tzinfo=UTC),
        price=100,
        status=status,
        seat_rows=1,
        seat_cols="AB"[:total],
    )


class Repo:
    def __init__(self, flight: Flight | None = None) -> None:
        self._flight = flight or _flight()
        self.status_updates: list[FlightStatus] = []

    async def search(self, *_a: object) -> list[Flight]:
        return [self._flight]

    async def get(self, _id: str) -> Flight | None:
        return self._flight

    async def update_status(self, _id: str, status: FlightStatus) -> Flight | None:
        self.status_updates.append(status)
        return self._flight

    async def mark_departed_if_active(
        self, _id: str, _departure_at: datetime, _delay_minutes: int
    ) -> Flight | None:
        if self._flight.status not in (
            FlightStatus.SCHEDULED,
            FlightStatus.DELAYED,
            FlightStatus.SOLD_OUT,
        ):
            return None
        self._flight = self._flight.with_status(FlightStatus.DEPARTED)
        return self._flight


class DepartureMarker:
    def __init__(self, repo: Repo) -> None:
        self._repo = repo

    async def execute(self, flight: Flight) -> Flight | None:
        return await self._repo.mark_departed_if_active(
            flight.id, flight.departure_at, flight.delay_minutes
        )


class Bookings:
    def __init__(self, conflict: bool = False, existing_codes: int = 0) -> None:
        self.conflict = conflict
        self.existing_codes = existing_codes
        self.created: list[Booking] = []
        self.booked: list[str] = []

    async def create(self, **kwargs: object) -> Booking:
        if self.conflict:
            raise BookingConflict("dup")
        booking = Booking(
            id=str(kwargs["booking_id"]),
            code=str(kwargs["code"]),
            flight_id=str(kwargs["flight_id"]),
            seats=list(kwargs["seats"]),  # type: ignore[arg-type]
            passenger=kwargs["passenger"],  # type: ignore[arg-type]
            total=int(kwargs["total"]),  # type: ignore[arg-type]
            created_at=kwargs["created_at"],  # type: ignore[arg-type]
        )
        self.created.append(booking)
        self.booked.extend(booking.seats)
        return booking

    async def get_by_code(self, code: str) -> Booking | None:
        return next((b for b in self.created if b.code == code), None)

    async def code_exists(self, _code: str) -> bool:
        return self.existing_codes > 0

    async def booked_seats(self, _flight_id: str) -> list[str]:
        return self.booked


class Locks:
    def __init__(self, expired: bool = False) -> None:
        self.expired = expired
        self.booked: list[str] = []

    async def assert_owned(self, _fid: str, _seats: list[str], _sid: str) -> None:
        if self.expired:
            raise LockExpired("expired")

    async def book(self, _fid: str, seats: list[str]) -> None:
        self.booked.extend(seats)


class Payments:
    def __init__(self, decline: bool = False) -> None:
        self.decline = decline

    async def charge(self, _card: CardDetails, _amount: int) -> object:
        if self.decline:
            raise PaymentDeclined("Pago rechazado")
        return object()


class Broker:
    def __init__(self) -> None:
        self.events: list[tuple[str, str, dict[str, object]]] = []
        self.global_events: list[tuple[str, dict[str, object]]] = []

    async def publish(self, fid: str, etype: str, payload: dict[str, object]) -> dict:
        self.events.append((fid, etype, payload))
        return {}

    async def publish_global(self, etype: str, payload: dict[str, object]) -> None:
        self.global_events.append((etype, payload))


def _use_case(
    repo=None,
    bookings=None,
    locks=None,
    payments=None,
    broker=None,
    clock=None,
    departure_marker=None,
) -> ConfirmBooking:
    return ConfirmBooking(  # type: ignore[arg-type]
        repo or Repo(),
        bookings or Bookings(),
        locks or Locks(),
        payments or Payments(),
        broker or Broker(),
        clock=clock,
        departure_marker=departure_marker,
    )


async def _confirm(use_case: ConfirmBooking, seats: list[str] = ["1A"]) -> Booking:
    return await use_case.execute(
        flight_id=FLIGHT, seats=seats, passenger=PASSENGER, card=CARD, session_id="me"
    )


async def test_confirm_success_publishes_seat_booked() -> None:
    broker = Broker()
    booking = await _confirm(_use_case(broker=broker), ["1A", "1B"])
    assert booking.total == 200
    assert booking.code.startswith("FB-")
    assert [e[1] for e in broker.events] == ["seat.booked", "seat.booked"]


async def test_confirm_fully_booked_flight_becomes_sold_out() -> None:
    repo, broker = Repo(_flight(total=2)), Broker()
    await _confirm(_use_case(repo=repo, broker=broker), ["1A", "1B"])
    assert repo.status_updates == [FlightStatus.SOLD_OUT]
    assert broker.global_events[0][0] == "flight.updated"


async def test_expired_lock_raises_410() -> None:
    with pytest.raises(LockExpiredError):
        await _confirm(_use_case(locks=Locks(expired=True)))


async def test_declined_payment_raises_402() -> None:
    with pytest.raises(PaymentDeclinedError):
        await _confirm(_use_case(payments=Payments(decline=True)))


async def test_conflicting_seat_raises_409() -> None:
    with pytest.raises(SeatBookedError):
        await _confirm(_use_case(bookings=Bookings(conflict=True)))


async def test_non_bookable_flight_raises_409() -> None:
    with pytest.raises(FlightNotBookableError):
        await _confirm(_use_case(repo=Repo(_flight(FlightStatus.CANCELLED))))


async def test_confirm_with_valid_lock_after_departure_is_rejected(fake_clock) -> None:
    fake_clock.set(datetime(2030, 1, 3, 0, 0, tzinfo=UTC))
    repo, bookings, broker = Repo(), Bookings(), Broker()

    with pytest.raises(FlightDepartedError):
        await _confirm(
            _use_case(
                repo=repo,
                bookings=bookings,
                broker=broker,
                clock=fake_clock,
                departure_marker=DepartureMarker(repo),
            )
        )

    assert bookings.created == []
    assert repo._flight.status is FlightStatus.DEPARTED


async def test_invalid_seat_raises_422() -> None:
    with pytest.raises(InvalidSeatError):
        await _confirm(_use_case(), ["9Z"])


async def test_empty_seats_raises_422() -> None:
    with pytest.raises(InvalidSeatError):
        await _confirm(_use_case(), [])


async def test_unknown_flight_raises_404() -> None:
    from app.domain.errors import NotFound

    repo = Repo()
    repo._flight = None  # type: ignore[assignment]
    with pytest.raises(NotFound):
        await _confirm(_use_case(repo=repo))
