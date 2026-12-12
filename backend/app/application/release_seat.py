"""Release a seat lock owned by the caller, publishing `seat.released`."""

from __future__ import annotations

from app.domain.errors import NotFound
from app.domain.lock_store import NotOwner, SeatLockStore
from app.domain.ports import FlightRepository
from app.domain.seat_errors import NotOwnerError
from app.infrastructure.redis_broker import RedisEventBroker


class ReleaseSeat:
    def __init__(
        self, flights: FlightRepository, locks: SeatLockStore, broker: RedisEventBroker
    ) -> None:
        self._flights = flights
        self._locks = locks
        self._broker = broker

    async def execute(self, flight_id: str, seat: str, session_id: str) -> None:
        flight = await self._flights.get(flight_id)
        if flight is None:
            raise NotFound("Vuelo no encontrado")
        try:
            await self._locks.release(flight_id, seat, session_id)
        except NotOwner:
            raise NotOwnerError("No eres el dueño de este bloqueo") from None
        await self._broker.publish(
            flight_id, "seat.released", {"seat": seat, "reason": "manual"}
        )
