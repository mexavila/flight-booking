"""Idempotently mark a scheduled flight as departed and broadcast its new status."""

from app.domain.flights import Flight, FlightStatus
from app.domain.ports import FlightRepository
from app.infrastructure.redis_broker import RedisEventBroker


class MarkFlightDeparted:
    def __init__(self, flights: FlightRepository, broker: RedisEventBroker) -> None:
        self._flights = flights
        self._broker = broker

    async def execute(self, flight_id: str) -> Flight | None:
        updated = await self._flights.mark_departed_if_active(flight_id)
        if updated is not None:
            payload: dict[str, object] = {
                "id": updated.id,
                "status": FlightStatus.DEPARTED.value,
                "delay_minutes": updated.delay_minutes,
                "departure_at": updated.effective_departure_at.isoformat(),
                "price": updated.price,
            }
            await self._broker.publish_global("flight.updated", payload)
            await self._broker.publish(flight_id, "flight.updated", payload)
            return updated
        return await self._flights.get(flight_id)
