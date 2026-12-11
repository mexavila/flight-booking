"""Flight REST endpoints."""

from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Query

from app.api.deps import GetFlightDep, SearchFlightsDep
from app.api.schemas import ErrorBody, FlightDTO

router = APIRouter(prefix="/api/flights", tags=["flights"])


@router.get("", response_model=list[FlightDTO])
async def search_flights(
    use_case: SearchFlightsDep,
    origin: str | None = Query(default=None, min_length=3, max_length=3),
    destination: str | None = Query(default=None, min_length=3, max_length=3),
    day: date | None = Query(default=None, alias="date"),
) -> list[FlightDTO]:
    flights = await use_case.execute(origin, destination, day)
    return [FlightDTO.from_domain(f) for f in flights]


@router.get("/{flight_id}", response_model=FlightDTO, responses={404: {"model": ErrorBody}})
async def get_flight(flight_id: str, use_case: GetFlightDep) -> FlightDTO:
    flight = await use_case.execute(flight_id)
    return FlightDTO.from_domain(flight)
