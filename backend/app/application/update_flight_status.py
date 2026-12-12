"""Change a flight status (and delay) and broadcast `flight.updated`.

Rules (Phase 7):
- A `DELAYED` status requires `delay_minutes >= 1`.
- Every other status forces `delay_minutes = 0` (the flight is no longer late).
- The event goes to the global list channel **and** the per-flight channel, so both the
  public list (US1) and an open seat map / dashboard react.
"""

from __future__ import annotations

from app.domain.errors import NotFound, ValidationError
from app.domain.flights import Flight, FlightStatus
from app.domain.ports import FlightRepository
from app.domain.seat_errors import FlightDepartedError
from app.infrastructure.redis_broker import RedisEventBroker


class UpdateFlightStatus:
    def __init__(self, repository: FlightRepository, broker: RedisEventBroker) -> None:
        self._repo = repository
        self._broker = broker

    async def execute(
        self, flight_id: str, status: FlightStatus, delay_minutes: int = 0
    ) -> Flight:
        current = await self._repo.get(flight_id)
        if current is None:
            raise NotFound("Vuelo no encontrado")
        if current.status is FlightStatus.DEPARTED and status is not FlightStatus.DEPARTED:
            raise FlightDepartedError("Un vuelo que ya salió no puede cambiar de estado")
        delay = self._normalise_delay(status, delay_minutes)
        flight = await self._persist(flight_id, status, delay)
        if flight is None:
            latest = await self._repo.get(flight_id)
            if latest is not None and latest.status is FlightStatus.DEPARTED:
                raise FlightDepartedError("Un vuelo que ya salió no puede cambiar de estado")
            raise NotFound("Vuelo no encontrado")
        await self._broadcast(flight)
        return flight

    @staticmethod
    def _normalise_delay(status: FlightStatus, delay_minutes: int) -> int:
        if status is FlightStatus.DELAYED:
            if delay_minutes < 1:
                raise ValidationError("Un vuelo retrasado requiere delay_minutes >= 1")
            return delay_minutes
        return 0

    async def _persist(
        self, flight_id: str, status: FlightStatus, delay: int
    ) -> Flight | None:
        setter = getattr(self._repo, "set_status_and_delay", None)
        if setter is not None:
            return await setter(flight_id, status, delay)  # type: ignore[no-any-return]
        # Fallback for repositories that only know `update_status` (no delay support).
        return await self._repo.update_status(flight_id, status)

    async def _broadcast(self, flight: Flight) -> None:
        payload: dict[str, object] = {
            "id": flight.id,
            "status": flight.status.value,
            "delay_minutes": flight.delay_minutes,
            "departure_at": flight.effective_departure_at.isoformat(),
            "price": flight.price,
        }
        await self._broker.publish_global("flight.updated", payload)
        await self._broker.publish(flight.id, "flight.updated", payload)
