"""FastAPI dependency wiring — the only place where concrete adapters are chosen."""

from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.application.get_flight import GetFlight
from app.application.search_flights import SearchFlights
from app.application.update_flight_status import UpdateFlightStatus
from app.infrastructure.db import get_session
from app.infrastructure.flight_repository import SqlFlightRepository
from app.infrastructure.redis_broker import RedisEventBroker

SessionDep = Annotated[AsyncSession, Depends(get_session)]


def get_broker(request: Request) -> RedisEventBroker:
    return RedisEventBroker(request.app.state.redis)


BrokerDep = Annotated[RedisEventBroker, Depends(get_broker)]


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
