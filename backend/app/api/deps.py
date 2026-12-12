"""FastAPI dependency wiring — the only place where concrete adapters are chosen."""

from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.application.confirm_booking import ConfirmBooking
from app.application.get_booking import GetBooking
from app.application.get_flight import GetFlight
from app.application.get_seat_map import BookedProvider, GetSeatMap, SeqProvider
from app.application.lock_seat import LockSeat
from app.application.release_seat import ReleaseSeat
from app.application.search_flights import SearchFlights
from app.application.update_flight_status import UpdateFlightStatus
from app.config import get_settings
from app.domain.lock_store import SeatLockStore
from app.domain.payments import MockPaymentGateway
from app.infrastructure.booked_seats import SqlBookedSeatsProvider
from app.infrastructure.booking_repository import SqlBookingRepository
from app.infrastructure.db import get_session
from app.infrastructure.flight_repository import SqlFlightRepository
from app.infrastructure.redis_broker import RedisEventBroker
from app.infrastructure.redis_lock_store import RedisSeatLockStore

SessionDep = Annotated[AsyncSession, Depends(get_session)]


def get_broker(request: Request) -> RedisEventBroker:
    return RedisEventBroker(request.app.state.redis)


BrokerDep = Annotated[RedisEventBroker, Depends(get_broker)]


def get_lock_store(request: Request) -> SeatLockStore:
    return RedisSeatLockStore(request.app.state.redis, get_settings().max_seats_per_session)


LockStoreDep = Annotated[SeatLockStore, Depends(get_lock_store)]


def get_seq_provider(broker: BrokerDep) -> SeqProvider:
    async def _seq(flight_id: str) -> int:
        return await broker.current_seq(flight_id)

    return _seq


def get_booked_provider(session: SessionDep) -> BookedProvider:
    return SqlBookedSeatsProvider(session)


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
    session: SessionDep, lock_store: LockStoreDep, broker: BrokerDep
) -> LockSeat:
    return LockSeat(SqlFlightRepository(session), lock_store, broker)


def get_release_seat(
    session: SessionDep, lock_store: LockStoreDep, broker: BrokerDep
) -> ReleaseSeat:
    return ReleaseSeat(SqlFlightRepository(session), lock_store, broker)


LockSeatDep = Annotated[LockSeat, Depends(get_lock_seat)]
ReleaseSeatDep = Annotated[ReleaseSeat, Depends(get_release_seat)]


def get_confirm_booking(
    session: SessionDep, lock_store: LockStoreDep, broker: BrokerDep
) -> ConfirmBooking:
    return ConfirmBooking(
        SqlFlightRepository(session),
        SqlBookingRepository(session),
        lock_store,
        MockPaymentGateway(),
        broker,
    )


def get_get_booking(session: SessionDep) -> GetBooking:
    return GetBooking(SqlBookingRepository(session))


ConfirmBookingDep = Annotated[ConfirmBooking, Depends(get_confirm_booking)]
GetBookingDep = Annotated[GetBooking, Depends(get_get_booking)]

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
