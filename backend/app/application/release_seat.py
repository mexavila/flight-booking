"""Release a seat lock owned by the caller, publishing `seat.released`."""

from __future__ import annotations

from app.application.mark_flight_departed import MarkFlightDeparted
from app.domain.errors import NotFound
from app.domain.flights import FlightStatus
from app.domain.lock_store import NotOwner, SeatLockStore
from app.domain.ports import Clock, FlightRepository
from app.domain.seat_errors import NotOwnerError
from app.infrastructure.clock import SystemClock
from app.infrastructure.redis_broker import RedisEventBroker


class ReleaseSeat:
    def __init__(
        self,
        flights: FlightRepository,
        locks: SeatLockStore,
        broker: RedisEventBroker,
        clock: Clock | None = None,
    ) -> None:
        self._flights = flights
        self._locks = locks
        self._broker = broker
        self._clock = clock or SystemClock()
        self._departure_marker = MarkFlightDeparted(flights, broker)

    async def execute(self, flight_id: str, seat: str, session_id: str) -> None:
        flight = await self._flights.get(flight_id)
        if flight is None:
            raise NotFound("Vuelo no encontrado")
        if flight.is_departed(self._clock.now()):
            if flight.status is not FlightStatus.DEPARTED:
                await self._departure_marker.execute(flight_id)
            return
        try:
            await self._locks.release(flight_id, seat, session_id)
        except NotOwner:
            raise NotOwnerError("No eres el dueño de este bloqueo") from None
        await self._broker.publish(
            flight_id, "seat.released", {"seat": seat, "reason": "manual"}
        )
