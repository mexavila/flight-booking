"""Admin reset: wipe a flight's bookings and locks, then ask clients to resync.

Order matters: DB first (truth), then Redis (cache), then the events.
- `flight.resync {reason:"reset"}` → clients discard deltas and refetch.
- `flight.occupancy` → counters refresh immediately (not waiting for coalescing).
"""

from __future__ import annotations

from dataclasses import dataclass

from app.application.get_occupancy import compute_occupancy
from app.domain.booking_repository import BookingRepository
from app.domain.errors import NotFound
from app.domain.flights import FlightStatus
from app.domain.lock_store import SeatLockStore
from app.domain.ports import FlightRepository
from app.infrastructure.redis_broker import RedisEventBroker


@dataclass(frozen=True)
class ResetResult:
    cleared_bookings: int
    cleared_locks: int


class AdminResetFlight:
    def __init__(
        self,
        flights: FlightRepository,
        bookings: BookingRepository,
        locks: SeatLockStore,
        broker: RedisEventBroker,
    ) -> None:
        self._flights = flights
        self._bookings = bookings
        self._locks = locks
        self._broker = broker

    async def execute(self, flight_id: str) -> ResetResult:
        flight = await self._flights.get(flight_id)
        if flight is None:
            raise NotFound("Vuelo no encontrado")

        cleared_bookings = await self._bookings.delete_for_flight(flight_id)
        cleared_locks = len(await self._locks.clear_all_locks(flight_id))
        await self._locks.rebuild_booked(flight_id, [])

        if flight.status is FlightStatus.SOLD_OUT:
            setter = getattr(self._flights, "set_status_and_delay", None)
            if setter is not None:
                await setter(flight_id, FlightStatus.SCHEDULED, 0)
            else:
                await self._flights.update_status(flight_id, FlightStatus.SCHEDULED)

        await self._broadcast(flight_id, flight.total_seats)
        return ResetResult(cleared_bookings=cleared_bookings, cleared_locks=cleared_locks)

    async def _broadcast(self, flight_id: str, total_seats: int) -> None:
        await self._broker.publish(flight_id, "flight.resync", {"reason": "reset"})
        occupancy = await compute_occupancy(
            flight_id, total_seats, self._locks, self._bookings.booked_seats
        )
        await self._broker.publish(
            flight_id,
            "flight.occupancy",
            {
                "available": occupancy.available,
                "locked": occupancy.locked,
                "booked": occupancy.booked,
                "total": occupancy.total,
            },
        )
        flight = await self._flights.get(flight_id)
        if flight is not None:
            await self._broker.publish_global(
                "flight.updated",
                {
                    "id": flight.id,
                    "status": flight.status.value,
                    "delay_minutes": flight.delay_minutes,
                    "departure_at": flight.effective_departure_at.isoformat(),
                },
            )
