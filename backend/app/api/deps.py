"""FastAPI dependency wiring — the only place where concrete adapters are chosen."""

from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.application.admin.reset_flight import AdminResetFlight
from app.application.admin.simulate import DemandSimulator
from app.application.admin.use_cases import (
    AdminBookSeats,
    AdminLockSeats,
    AdminReleaseSeats,
)
from app.application.confirm_booking import ConfirmBooking
from app.application.get_booking import GetBooking
from app.application.get_flight import GetFlight
from app.application.get_occupancy import GetOccupancy
from app.application.get_seat_map import BookedProvider, GetSeatMap, SeqProvider
from app.application.lock_seat import LockSeat
from app.application.mark_flight_departed import MarkFlightDeparted
from app.application.occupancy_publisher import OccupancyPublisher, TotalProvider
from app.application.release_seat import ReleaseSeat
from app.application.reschedule_flight import RescheduleFlight
from app.application.search_flights import SearchFlights
from app.application.update_flight_status import UpdateFlightStatus
from app.config import get_settings
from app.domain.lock_store import SeatLockStore
from app.domain.payments import MockPaymentGateway
from app.domain.ports import Clock
from app.infrastructure.booked_seats import SqlBookedSeatsProvider
from app.infrastructure.booking_repository import SqlBookingRepository
from app.infrastructure.clock import SystemClock
from app.infrastructure.db import get_session
from app.infrastructure.flight_repository import SqlFlightRepository
from app.infrastructure.rate_limiter import RateLimiter
from app.infrastructure.redis_broker import RedisEventBroker
from app.infrastructure.redis_lock_store import RedisSeatLockStore

SessionDep = Annotated[AsyncSession, Depends(get_session)]


def get_clock() -> Clock:
    return SystemClock()


ClockDep = Annotated[Clock, Depends(get_clock)]


def get_broker(request: Request) -> RedisEventBroker:
    return RedisEventBroker(request.app.state.redis)


BrokerDep = Annotated[RedisEventBroker, Depends(get_broker)]


def get_lock_store(request: Request) -> SeatLockStore:
    return RedisSeatLockStore(request.app.state.redis, get_settings().max_seats_per_session)


LockStoreDep = Annotated[SeatLockStore, Depends(get_lock_store)]


def get_rate_limiter(request: Request) -> RateLimiter:
    return RateLimiter(request.app.state.redis, limit=30, window_seconds=60)


RateLimiterDep = Annotated[RateLimiter, Depends(get_rate_limiter)]


def get_seq_provider(broker: BrokerDep) -> SeqProvider:
    async def _seq(flight_id: str) -> int:
        return await broker.current_seq(flight_id)

    return _seq


def get_booked_provider(session: SessionDep) -> BookedProvider:
    return SqlBookedSeatsProvider(session)


def get_flight_total_provider(session: SessionDep) -> TotalProvider:
    repo = SqlFlightRepository(session)

    async def _total(flight_id: str) -> int:
        flight = await repo.get(flight_id)
        return flight.total_seats if flight else 0

    return _total


def get_occupancy_publisher(
    session: SessionDep, lock_store: LockStoreDep, broker: BrokerDep
) -> OccupancyPublisher:
    return OccupancyPublisher(
        lock_store,
        broker,
        get_booked_provider(session),
        get_flight_total_provider(session),
        get_settings().occupancy_coalesce_ms,
    )


OccupancyPublisherDep = Annotated[OccupancyPublisher, Depends(get_occupancy_publisher)]


def get_seat_map(
    session: SessionDep,
    lock_store: LockStoreDep,
    broker: BrokerDep,
) -> GetSeatMap:
    return GetSeatMap(
        SqlFlightRepository(session),
        lock_store,
        get_booked_provider(session),
        get_seq_provider(broker),
    )


SeatMapDep = Annotated[GetSeatMap, Depends(get_seat_map)]


def get_lock_seat(
    session: SessionDep,
    lock_store: LockStoreDep,
    broker: BrokerDep,
    occupancy: OccupancyPublisherDep,
    request: Request,
) -> LockSeat:
    flights = SqlFlightRepository(session)
    departure_marker = _departure_marker(session, flights, lock_store, broker, request)
    return LockSeat(
        flights, lock_store, broker, occupancy=occupancy, departure_marker=departure_marker
    )


def get_release_seat(
    session: SessionDep, lock_store: LockStoreDep, broker: BrokerDep, request: Request
) -> ReleaseSeat:
    flights = SqlFlightRepository(session)
    departure_marker = _departure_marker(session, flights, lock_store, broker, request)
    return ReleaseSeat(flights, lock_store, broker, departure_marker=departure_marker)


LockSeatDep = Annotated[LockSeat, Depends(get_lock_seat)]
ReleaseSeatDep = Annotated[ReleaseSeat, Depends(get_release_seat)]


def get_confirm_booking(
    session: SessionDep,
    lock_store: LockStoreDep,
    broker: BrokerDep,
    request: Request,
    clock: ClockDep,
) -> ConfirmBooking:
    flights = SqlFlightRepository(session)
    departure_marker = _departure_marker(session, flights, lock_store, broker, request)
    return ConfirmBooking(
        flights,
        SqlBookingRepository(session),
        lock_store,
        MockPaymentGateway(),
        broker,
        clock=clock,
        departure_marker=departure_marker,
    )


def get_get_booking(session: SessionDep) -> GetBooking:
    return GetBooking(SqlBookingRepository(session))


ConfirmBookingDep = Annotated[ConfirmBooking, Depends(get_confirm_booking)]
GetBookingDep = Annotated[GetBooking, Depends(get_get_booking)]


def get_occupancy(session: SessionDep, lock_store: LockStoreDep) -> GetOccupancy:
    return GetOccupancy(
        SqlFlightRepository(session), lock_store, SqlBookedSeatsProvider(session)
    )


OccupancyDep = Annotated[GetOccupancy, Depends(get_occupancy)]


# --- Admin (Phase 7) -----------------------------------------------------------------


def get_admin_book(
    session: SessionDep, lock_store: LockStoreDep, broker: BrokerDep, request: Request
) -> AdminBookSeats:
    flights = SqlFlightRepository(session)
    return AdminBookSeats(
        flights,
        SqlBookingRepository(session),
        lock_store,
        broker,
        departure_marker=_departure_marker(session, flights, lock_store, broker, request),
    )


def get_admin_lock(
    session: SessionDep, lock_store: LockStoreDep, broker: BrokerDep, request: Request
) -> AdminLockSeats:
    flights = SqlFlightRepository(session)
    return AdminLockSeats(
        flights,
        SqlBookingRepository(session),
        lock_store,
        broker,
        max_ttl_seconds=get_settings().admin_lock_ttl_max_seconds,
        departure_marker=_departure_marker(session, flights, lock_store, broker, request),
    )


def get_admin_release(
    session: SessionDep, lock_store: LockStoreDep, broker: BrokerDep
) -> AdminReleaseSeats:
    return AdminReleaseSeats(SqlFlightRepository(session), lock_store, broker)


def get_admin_reset(
    session: SessionDep, lock_store: LockStoreDep, broker: BrokerDep
) -> AdminResetFlight:
    return AdminResetFlight(
        SqlFlightRepository(session), SqlBookingRepository(session), lock_store, broker
    )


AdminBookDep = Annotated[AdminBookSeats, Depends(get_admin_book)]
AdminLockDep = Annotated[AdminLockSeats, Depends(get_admin_lock)]
AdminReleaseDep = Annotated[AdminReleaseSeats, Depends(get_admin_release)]
AdminResetDep = Annotated[AdminResetFlight, Depends(get_admin_reset)]


def get_simulator(request: Request) -> DemandSimulator:
    """The app-wide registry (one simulation per flight, shared by start/stop/list).

    Created lazily and cached on `app.state`; the lifespan replaces it with the one
    wired to the live Redis client and stops its tasks on shutdown.
    """
    simulator = getattr(request.app.state, "simulator", None)
    if simulator is None:
        from app.infrastructure.redis_client import create_redis
        from app.main import build_simulator

        redis = getattr(request.app.state, "redis", None)
        if redis is None:
            redis = create_redis()
            request.app.state.redis = redis
        simulator = build_simulator(redis, get_settings())
        request.app.state.simulator = simulator
    return simulator


SimulatorDep = Annotated[DemandSimulator, Depends(get_simulator)]


def _departure_marker(
    session: AsyncSession,
    flights: SqlFlightRepository,
    locks: SeatLockStore,
    broker: RedisEventBroker,
    request: Request,
) -> MarkFlightDeparted:
    simulator = get_simulator(request)
    return MarkFlightDeparted(
        flights,
        locks,
        broker,
        SqlBookingRepository(session).booked_seats,
        simulator.stop,
    )

__all__ = [
    "SessionDep",
    "BrokerDep",
    "LockStoreDep",
    "SearchFlightsDep",
    "GetFlightDep",
    "UpdateStatusDep",
    "SeatMapDep",
    "LockSeatDep",
    "ReleaseSeatDep",
    "ConfirmBookingDep",
    "GetBookingDep",
    "OccupancyDep",
    "AdminBookDep",
    "AdminLockDep",
    "AdminReleaseDep",
    "AdminResetDep",
    "SimulatorDep",
]


async def get_search_flights(session: SessionDep) -> AsyncIterator[SearchFlights]:
    yield SearchFlights(SqlFlightRepository(session))


async def get_get_flight(session: SessionDep) -> AsyncIterator[GetFlight]:
    yield GetFlight(SqlFlightRepository(session))


async def get_update_status(
    session: SessionDep, broker: BrokerDep
) -> AsyncIterator[UpdateFlightStatus]:
    yield UpdateFlightStatus(SqlFlightRepository(session), broker)


SearchFlightsDep = Annotated[SearchFlights, Depends(get_search_flights)]
GetFlightDep = Annotated[GetFlight, Depends(get_get_flight)]
UpdateStatusDep = Annotated[UpdateFlightStatus, Depends(get_update_status)]


async def get_reschedule_flight(
    session: SessionDep, broker: BrokerDep
) -> RescheduleFlight:
    return RescheduleFlight(SqlFlightRepository(session), broker)


RescheduleFlightDep = Annotated[RescheduleFlight, Depends(get_reschedule_flight)]
