"""Reschedule a flight from the admin test panel and broadcast the new schedule."""

from __future__ import annotations

from datetime import timedelta

from app.domain.errors import NotFound, ValidationError
from app.domain.flights import Flight
from app.domain.ports import Clock, FlightRescheduler
from app.infrastructure.clock import SystemClock
from app.infrastructure.redis_broker import RedisEventBroker


class RescheduleFlight:
    def __init__(
        self,
        repository: FlightRescheduler,
        broker: RedisEventBroker,
        clock: Clock | None = None,
    ) -> None:
        self._repo = repository
        self._broker = broker
        self._clock = clock or SystemClock()

    async def execute(self, flight_id: str, minutes_from_now: int) -> Flight:
        if not 1 <= minutes_from_now <= 1440:
            raise ValidationError("minutes_from_now debe estar entre 1 y 1440")
        departure_at = self._clock.now() + timedelta(minutes=minutes_from_now)
        flight = await self._repo.reschedule(flight_id, departure_at)
        if flight is None:
            raise NotFound("Vuelo no encontrado")
        payload: dict[str, object] = {
            "id": flight.id,
            "status": flight.status.value,
            "delay_minutes": flight.delay_minutes,
            "departure_at": flight.effective_departure_at.isoformat(),
            "price": flight.price,
        }
        await self._broker.publish_global("flight.updated", payload)
        await self._broker.publish(flight.id, "flight.updated", payload)
        return flight
