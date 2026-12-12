"""P7.3 — admin use cases with fake ports: applied/skipped, force, selectors, reset."""

from __future__ import annotations

import random
from datetime import UTC, datetime

import pytest

from app.application.admin.reset_flight import AdminResetFlight
from app.application.admin.selector import SeatSelector, SeatSelectorResolver
from app.application.admin.use_cases import (
    AdminBookSeats,
    AdminLockSeats,
    AdminReleaseSeats,
)
from app.domain.booking_repository import BookingConflict
from app.domain.bookings import Booking, Passenger
from app.domain.flights import Flight, FlightStatus
from app.domain.seat_errors import FlightDepartedError
from tests.backend.unit.locks.fake_store import FakeSeatLockStore

FLIGHT = "f1"


def _flight(rows: int = 2, cols: str = "ABCD", status: FlightStatus = FlightStatus.SCHEDULED) -> Flight:
    return Flight(
        id=FLIGHT,
        origin="BOG",
        destination="MDE",
        departure_at=datetime(2030, 1, 3, 6, 0, tzinfo=UTC),
        price=100,
        status=status,
        seat_rows=rows,
        seat_cols=cols,
    )


class Repo:
    def __init__(self, flight: Flight | None = None) -> None:
        self.flight = flight or _flight()
        self.status_updates: list[FlightStatus] = []

    async def search(self, *_a: object) -> list[Flight]:
        return [self.flight]

    async def get(self, _id: str) -> Flight | None:
        return self.flight

    async def update_status(self, _id: str, status: FlightStatus) -> Flight | None:
        self.status_updates.append(status)
        return self.flight

    async def mark_departed_if_active(
        self, _id: str, _departure_at: datetime, _delay_minutes: int
    ) -> Flight | None:
        if self.flight.status not in (
            FlightStatus.SCHEDULED,
            FlightStatus.DELAYED,
            FlightStatus.SOLD_OUT,
        ):
            return None
        self.flight = self.flight.with_status(FlightStatus.DEPARTED)
        return self.flight

    async def set_status_and_delay(
        self, _id: str, status: FlightStatus, delay: int
    ) -> Flight:
        self.status_updates.append(status)
        return self.flight.with_status(status, delay)


class Bookings:
    def __init__(self, booked: list[str] | None = None, conflicts: int = 0) -> None:
        self.booked = list(booked or [])
        self.conflicts = conflicts  # how many create() calls still conflict
        self.created: list[Booking] = []
        self.deleted = 0

    async def create(self, **kw: object) -> Booking:
        seats = list(kw["seats"])  # type: ignore[arg-type]
        if self.conflicts > 0:
            self.conflicts -= 1
            raise BookingConflict("dup")
        clash = set(seats) & set(self.booked)
        if clash:
            raise BookingConflict("dup")
        booking = Booking(
            id=str(kw["booking_id"]),
            code=str(kw["code"]),
            flight_id=str(kw["flight_id"]),
            seats=seats,
            passenger=kw["passenger"],  # type: ignore[arg-type]
            total=int(kw["total"]),  # type: ignore[arg-type]
            created_at=kw["created_at"],  # type: ignore[arg-type]
        )
        self.created.append(booking)
        self.booked.extend(seats)
        return booking

    async def code_exists(self, _code: str) -> bool:
        return False

    async def get_by_code(self, code: str) -> Booking | None:
        return next((b for b in self.created if b.code == code), None)

    async def booked_seats(self, _fid: str) -> list[str]:
        return list(self.booked)

    async def count_all(self) -> int:
        return len(self.created)

    async def delete_for_flight(self, _fid: str) -> int:
        self.deleted = len(self.created)
        self.created = []
        self.booked = []
        return self.deleted


class Broker:
    def __init__(self) -> None:
        self.events: list[tuple[str, str, dict[str, object]]] = []
        self.global_events: list[tuple[str, dict[str, object]]] = []

    async def publish(self, fid: str, etype: str, payload: dict[str, object]) -> dict:
        self.events.append((fid, etype, payload))
        return {}

    async def publish_global(self, etype: str, payload: dict[str, object]) -> None:
        self.global_events.append((etype, payload))


class DepartureMarker:
    def __init__(self, repo: Repo) -> None:
        self._repo = repo

    async def execute(self, flight: Flight) -> Flight | None:
        return await self._repo.mark_departed_if_active(
            flight.id, flight.departure_at, flight.delay_minutes
        )


def _book(
    bookings: Bookings, broker: Broker, repo: Repo | None = None, clock=None
) -> AdminBookSeats:
    flight_repo = repo or Repo()
    return AdminBookSeats(
        flight_repo,
        bookings,
        FakeSeatLockStore(),
        broker,
        clock=clock,
        departure_marker=DepartureMarker(flight_repo),
    )  # type: ignore[arg-type]


async def test_book_selected_seats_creates_one_booking() -> None:
    bookings, broker = Bookings(), Broker()
    result = await _book(bookings, broker).execute(FLIGHT, SeatSelector(seats=["1A", "1B"]))
    assert result.applied == ["1A", "1B"]
    assert result.skipped == []
    assert result.booking_code and result.booking_code.startswith("FB-")
    assert len(bookings.created) == 1
    assert bookings.created[0].total == 0
    assert bookings.created[0].passenger.name == "Reserva de prueba (admin)"
    assert [e[1] for e in broker.events] == ["seat.booked", "seat.booked"]


async def test_admin_book_after_departure_is_rejected(fake_clock) -> None:
    fake_clock.set(datetime(2030, 1, 3, 6, 0, tzinfo=UTC))
    bookings = Bookings()

    with pytest.raises(FlightDepartedError):
        await _book(bookings, Broker(), clock=fake_clock).execute(
            FLIGHT, SeatSelector(seats=["1A"])
        )

    assert bookings.created == []


async def test_admin_lock_after_departure_is_rejected(fake_clock) -> None:
    fake_clock.set(datetime(2030, 1, 3, 6, 0, tzinfo=UTC))
    repo = Repo()
    store = FakeSeatLockStore()
    use_case = AdminLockSeats(
        repo,
        Bookings(),
        store,
        Broker(),
        clock=fake_clock,
        departure_marker=DepartureMarker(repo),
    )  # type: ignore[arg-type]

    with pytest.raises(FlightDepartedError):
        await use_case.execute(FLIGHT, SeatSelector(seats=["1A"]), ttl_seconds=60)

    assert await store.active_locks(FLIGHT, int(fake_clock.now().timestamp() * 1000)) == []


async def test_book_skips_already_booked_seats() -> None:
    bookings, broker = Bookings(booked=["1A"]), Broker()
    result = await _book(bookings, broker).execute(FLIGHT, SeatSelector(seats=["1A", "1B"]))
    assert result.applied == ["1B"]
    assert [(s.seat, s.reason) for s in result.skipped] == [("1A", "SEAT_BOOKED")]


async def test_book_skips_seats_locked_by_a_user() -> None:
    store = FakeSeatLockStore()
    now = int(datetime.now(UTC).timestamp() * 1000)
    await store.lock(FLIGHT, "1C", "user-1", 60_000, now)
    result = await AdminBookSeats(  # type: ignore[arg-type]
        Repo(), Bookings(), store, Broker()
    ).execute(FLIGHT, SeatSelector(seats=["1C"]))
    assert result.applied == []
    assert [(s.seat, s.reason) for s in result.skipped] == [("1C", "SEAT_LOCKED_BY_OTHER")]


async def test_book_force_steals_a_user_lock() -> None:
    store = FakeSeatLockStore()
    now = int(datetime.now(UTC).timestamp() * 1000)
    await store.lock(FLIGHT, "1C", "user-1", 60_000, now)
    result = await AdminBookSeats(  # type: ignore[arg-type]
        Repo(), Bookings(), store, Broker()
    ).execute(FLIGHT, SeatSelector(seats=["1C"]), force=True)
    assert result.applied == ["1C"]
    assert await store.active_locks(FLIGHT, now) == []


async def test_book_all_fills_the_flight_and_marks_sold_out() -> None:
    repo = Repo(_flight(rows=1, cols="AB"))
    bookings, broker = Bookings(), Broker()
    result = await _book(bookings, broker, repo).execute(FLIGHT, SeatSelector(all=True))
    assert result.applied == ["1A", "1B"]
    assert repo.status_updates == [FlightStatus.SOLD_OUT]
    assert broker.global_events[0][0] == "flight.updated"


async def test_book_falls_back_to_per_seat_on_conflict() -> None:
    repo = Repo(_flight(rows=1, cols="AB"))
    # First batch conflicts, then per-seat inserts: seat 1A is taken concurrently.
    bookings, broker = Bookings(booked=["1A"]), Broker()
    result = await _book(bookings, broker, repo).execute(FLIGHT, SeatSelector(seats=["1B"]))
    assert result.applied == ["1B"]


async def test_book_race_conflict_skips_the_contested_seat() -> None:
    bookings = Bookings(conflicts=1)
    bookings.booked = ["1A"]  # the other session won seat 1A while we were writing
    result = await _book(bookings, Broker()).execute(FLIGHT, SeatSelector(seats=["1A", "1B"]))
    assert result.applied == ["1B"]
    assert [(s.seat, s.reason) for s in result.skipped] == [("1A", "SEAT_BOOKED")]


async def test_book_bypasses_flight_not_bookable() -> None:
    """Admin ops must work even on a CANCELLED flight (test tool)."""
    repo = Repo(_flight(status=FlightStatus.CANCELLED))
    result = await _book(Bookings(), Broker(), repo).execute(FLIGHT, SeatSelector(seats=["1A"]))
    assert result.applied == ["1A"]


async def test_book_unknown_flight_raises() -> None:
    from app.domain.errors import NotFound

    repo = Repo()
    repo.flight = None  # type: ignore[assignment]
    with pytest.raises(NotFound):
        await _book(Bookings(), Broker(), repo).execute(FLIGHT, SeatSelector(seats=["1A"]))


async def test_book_invalid_seat_is_skipped() -> None:
    result = await _book(Bookings(), Broker()).execute(FLIGHT, SeatSelector(seats=["9Z"]))
    assert result.applied == []
    assert result.skipped[0].reason == "SEAT_BOOKED"


# --- Lock -----------------------------------------------------------------------------


async def test_lock_selected_seats_uses_admin_owner_and_ttl() -> None:
    store, broker = FakeSeatLockStore(), Broker()
    result = await AdminLockSeats(  # type: ignore[arg-type]
        Repo(), Bookings(), store, broker
    ).execute(FLIGHT, SeatSelector(seats=["1A"]), ttl_seconds=30)
    assert result.applied == ["1A"]
    info = (await store.active_locks(FLIGHT, int(datetime.now(UTC).timestamp() * 1000)))[0]
    assert info.session_id.startswith("admin:")
    assert [e[1] for e in broker.events] == ["seat.locked"]


async def test_lock_ttl_is_clamped() -> None:
    store, broker = FakeSeatLockStore(), Broker()
    use_case = AdminLockSeats(  # type: ignore[arg-type]
        Repo(), Bookings(), store, broker, max_ttl_seconds=3600
    )
    now = int(datetime.now(UTC).timestamp() * 1000)
    await use_case.execute(FLIGHT, SeatSelector(seats=["1A"]), ttl_seconds=99999)
    info = (await store.active_locks(FLIGHT, now))[0]
    assert 3590_000 <= info.expires_at_ms - now <= 3601_000


async def test_lock_skips_booked_and_other_locks() -> None:
    store = FakeSeatLockStore()
    now = int(datetime.now(UTC).timestamp() * 1000)
    await store.lock(FLIGHT, "1B", "user", 60_000, now)
    result = await AdminLockSeats(  # type: ignore[arg-type]
        Repo(), Bookings(booked=["1A"]), store, Broker()
    ).execute(FLIGHT, SeatSelector(seats=["1A", "1B"]), ttl_seconds=30)
    assert result.applied == []
    assert {s.reason for s in result.skipped} == {"SEAT_BOOKED", "SEAT_LOCKED_BY_OTHER"}


async def test_lock_ignores_max_seats_per_session() -> None:
    """An admin can lock more seats than a normal user (synthetic owner per seat)."""
    store, broker = FakeSeatLockStore(), Broker()
    result = await AdminLockSeats(  # type: ignore[arg-type]
        Repo(_flight(rows=2, cols="ABCDE")), Bookings(), store, broker
    ).execute(FLIGHT, SeatSelector(all=True), ttl_seconds=30)
    assert len(result.applied) == 10


# --- Release --------------------------------------------------------------------------


async def test_release_all_emits_forced_reason() -> None:
    store, broker = FakeSeatLockStore(), Broker()
    now = int(datetime.now(UTC).timestamp() * 1000)
    await store.lock(FLIGHT, "1A", "user", 60_000, now)
    await store.lock(FLIGHT, "1B", "admin:x", 60_000, now)
    released = await AdminReleaseSeats(Repo(), store, broker).execute(FLIGHT, SeatSelector(all=True))
    assert sorted(released) == ["1A", "1B"]
    assert [e[2]["reason"] for e in broker.events] == ["forced", "forced"]
    assert await store.active_locks(FLIGHT, now) == []


async def test_release_selected_seats() -> None:
    store, broker = FakeSeatLockStore(), Broker()
    now = int(datetime.now(UTC).timestamp() * 1000)
    await store.lock(FLIGHT, "2A", "user", 60_000, now)
    released = await AdminReleaseSeats(Repo(), store, broker).execute(  # type: ignore[arg-type]
        FLIGHT, SeatSelector(seats=["2A", "2B"])
    )
    assert released == ["2A"]  # 2B had no lock
    assert len(await store.active_locks(FLIGHT, now)) == 0


# --- Reset ----------------------------------------------------------------------------


async def test_reset_clears_bookings_and_locks_and_resyncs() -> None:
    repo, bookings, store, broker = Repo(), Bookings(), FakeSeatLockStore(), Broker()
    await bookings.create(
        booking_id="b1",
        code="FB-AAA111",
        flight_id=FLIGHT,
        seats=["1A"],
        passenger=Passenger(name="x", email="x@e.co"),
        total=0,
        created_at=datetime.now(UTC),
    )
    now = int(datetime.now(UTC).timestamp() * 1000)
    await store.lock(FLIGHT, "1B", "user", 60_000, now)
    result = await AdminResetFlight(repo, bookings, store, broker).execute(FLIGHT)  # type: ignore[arg-type]
    assert result.cleared_bookings == 1
    assert result.cleared_locks == 1
    assert await bookings.booked_seats(FLIGHT) == []
    types = [e[1] for e in broker.events]
    assert types[0] == "flight.resync"
    assert "flight.occupancy" in types


async def test_reset_sold_out_flight_returns_to_scheduled() -> None:
    repo = Repo(_flight(status=FlightStatus.SOLD_OUT))
    await AdminResetFlight(repo, Bookings(), FakeSeatLockStore(), Broker()).execute(FLIGHT)  # type: ignore[arg-type]
    assert repo.status_updates == [FlightStatus.SCHEDULED]


# --- Selector -------------------------------------------------------------------------


def test_selector_random_picks_available_only() -> None:
    resolver = SeatSelectorResolver(rng=random.Random(0))
    status = resolver.resolve(
        ["1A", "1B", "1C"], booked={"1A"}, locked_by_others={"1B"},
        selector=SeatSelector(count=1, pick="random"),
    )
    assert status.available == ["1C"]


def test_selector_first_is_deterministic() -> None:
    resolver = SeatSelectorResolver()
    status = resolver.resolve(
        ["1A", "1B", "1C"], set(), set(), SeatSelector(count=2, pick="first")
    )
    assert status.available == ["1A", "1B"]


def test_selector_all_returns_every_free_seat() -> None:
    resolver = SeatSelectorResolver()
    status = resolver.resolve(["1A", "1B"], booked={"1A"}, locked_by_others=set(), selector=SeatSelector(all=True))
    assert status.available == ["1B"]


def test_selector_explicit_seats_classifies_reasons() -> None:
    resolver = SeatSelectorResolver()
    status = resolver.resolve(
        ["1A", "1B", "1C"], booked={"1A"}, locked_by_others={"1B"},
        selector=SeatSelector(seats=["1A", "1B", "1C"]),
    )
    assert status.available == ["1C"]
    assert dict(status.skipped()) == {"1A": "SEAT_BOOKED", "1B": "SEAT_LOCKED_BY_OTHER"}
