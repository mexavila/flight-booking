"""Flight REST endpoints."""

from __future__ import annotations

from datetime import date
from math import ceil

from fastapi import APIRouter, Query

from app.api.deps import GetFlightDep, SearchFlightsDep
from app.api.schemas import ErrorBody, FlightDTO, PaginatedFlightsDTO

router = APIRouter(prefix="/api/flights", tags=["flights"])


@router.get("", response_model=list[FlightDTO])
async def search_flights(
    use_case: SearchFlightsDep,
    origin: str | None = Query(default=None, min_length=3, max_length=3),
    destination: str | None = Query(default=None, min_length=3, max_length=3),
    day: date | None = Query(default=None, alias="date"),
    include_departed: bool = Query(default=False),
) -> list[FlightDTO]:
    flights = await use_case.execute(origin, destination, day, include_departed)
    return [FlightDTO.from_domain(f) for f in flights]


@router.get("/history", response_model=PaginatedFlightsDTO)
async def search_history(
    use_case: SearchFlightsDep,
    origin: str | None = Query(default=None, min_length=3, max_length=3),
    destination: str | None = Query(default=None, min_length=3, max_length=3),
    day: date | None = Query(default=None, alias="date"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
) -> PaginatedFlightsDTO:
    flights, total = await use_case.history(origin, destination, day, page, page_size)
    return PaginatedFlightsDTO(
        items=[FlightDTO.from_domain(f) for f in flights],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=ceil(total / page_size) if total else 0,
    )


@router.get("/{flight_id}", response_model=FlightDTO, responses={404: {"model": ErrorBody}})
async def get_flight(flight_id: str, use_case: GetFlightDep) -> FlightDTO:
    flight = await use_case.execute(flight_id)
    return FlightDTO.from_domain(flight)
