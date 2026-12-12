"""Idempotently mark a flight departed, clear its locks, and publish its new state."""

from typing import Protocol

from app.application.get_occupancy import compute_occupancy
from app.domain.flights import Flight, FlightStatus
from app.domain.lock_store import SeatLockStore
from app.domain.ports import FlightRepository
from app.infrastructure.redis_broker import RedisEventBroker


class BookedProvider(Protocol):
    async def __call__(self, flight_id: str) -> list[str]: ...


class SimulationStopper(Protocol):
    async def __call__(self, flight_id: str) -> bool: ...


class MarkFlightDeparted:
    def __init__(
        self,
        flights: FlightRepository,
        locks: SeatLockStore,
        broker: RedisEventBroker,
        booked_seats: BookedProvider,
        stop_simulation: SimulationStopper | None = None,
    ) -> None:
        self._flights = flights
        self._locks = locks
        self._broker = broker
        self._booked_seats = booked_seats
        self._stop_simulation = stop_simulation

    async def execute(self, flight: Flight) -> Flight | None:
        updated = await self._flights.mark_departed_if_active(
            flight.id, flight.departure_at, flight.delay_minutes
        )
        if updated is not None:
            await self._locks.clear_all_locks(flight.id)
            if self._stop_simulation is not None:
                await self._stop_simulation(flight.id)
            payload: dict[str, object] = {
                "id": updated.id,
                "status": FlightStatus.DEPARTED.value,
                "delay_minutes": updated.delay_minutes,
                "departure_at": updated.effective_departure_at.isoformat(),
                "price": updated.price,
            }
            await self._broker.publish_global("flight.updated", payload)
            await self._broker.publish(flight.id, "flight.updated", payload)
            await self._broker.publish(flight.id, "flight.resync", {"reason": "departed"})
            occupancy = await compute_occupancy(
                flight.id,
                updated.total_seats,
                self._locks,
                self._booked_seats,
            )
            await self._broker.publish(
                flight.id,
                "flight.occupancy",
                {
                    "available": occupancy.available,
                    "locked": occupancy.locked,
                    "booked": occupancy.booked,
                    "total": occupancy.total,
                },
            )
            return updated
        return await self._flights.get(flight.id)
