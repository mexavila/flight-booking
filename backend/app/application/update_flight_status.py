"""Change a flight status and broadcast `flight.updated` to all list clients."""

from __future__ import annotations

from app.domain.errors import NotFound
from app.domain.flights import Flight, FlightStatus
from app.domain.ports import FlightRepository
from app.infrastructure.redis_broker import RedisEventBroker


class UpdateFlightStatus:
    def __init__(self, repository: FlightRepository, broker: RedisEventBroker) -> None:
        self._repo = repository
        self._broker = broker

    async def execute(self, flight_id: str, status: FlightStatus) -> Flight:
        flight = await self._repo.update_status(flight_id, status)
        if flight is None:
            raise NotFound("Vuelo no encontrado")
        await self._broker.publish_global(
            "flight.updated",
            {
                "id": flight.id,
                "status": flight.status.value,
                "departure": flight.departure_at.isoformat(),
                "price": flight.price,
            },
        )
        return flight
