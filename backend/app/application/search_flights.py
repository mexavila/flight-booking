"""Flight use cases: search and get by id."""

from __future__ import annotations

from datetime import date

from app.domain.flights import Flight
from app.domain.ports import FlightRepository


class SearchFlights:
    def __init__(self, repository: FlightRepository) -> None:
        self._repo = repository

    async def execute(
        self, origin: str | None, destination: str | None, day: date | None
    ) -> list[Flight]:
        origin_n = origin.upper() if origin else None
        destination_n = destination.upper() if destination else None
        return await self._repo.search(origin_n, destination_n, day)
