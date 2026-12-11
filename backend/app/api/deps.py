"""FastAPI dependency wiring — the only place where concrete adapters are chosen."""

from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.application.get_flight import GetFlight
from app.application.search_flights import SearchFlights
from app.infrastructure.db import get_session
from app.infrastructure.flight_repository import SqlFlightRepository

SessionDep = Annotated[AsyncSession, Depends(get_session)]


async def get_search_flights(session: SessionDep) -> AsyncIterator[SearchFlights]:
    yield SearchFlights(SqlFlightRepository(session))


async def get_get_flight(session: SessionDep) -> AsyncIterator[GetFlight]:
    yield GetFlight(SqlFlightRepository(session))


SearchFlightsDep = Annotated[SearchFlights, Depends(get_search_flights)]
GetFlightDep = Annotated[GetFlight, Depends(get_get_flight)]
