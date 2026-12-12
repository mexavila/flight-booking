"""Get a single flight by id, raising NotFound when missing."""

from __future__ import annotations

from app.domain.errors import NotFound
from app.domain.flights import Flight
from app.domain.ports import FlightRepository


class GetFlight:
    def __init__(self, repository: FlightRepository) -> None:
        self._repo = repository

    async def execute(self, flight_id: str) -> Flight:
        flight = await self._repo.get(flight_id)
        if flight is None:
            raise NotFound("Vuelo no encontrado")
        return flight
