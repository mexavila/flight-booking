"""Domain ports (Protocols) implemented by infrastructure adapters."""

from __future__ import annotations

from datetime import date, datetime
from typing import Protocol

from app.domain.flights import Flight, FlightStatus


class FlightRepository(Protocol):
    async def search(
        self,
        origin: str | None,
        destination: str | None,
        day: date | None,
        include_departed: bool = False,
    ) -> list[Flight]: ...

    async def search_history(
        self,
        origin: str | None,
        destination: str | None,
        day: date | None,
        offset: int,
        limit: int,
    ) -> tuple[list[Flight], int]: ...

    async def get(self, flight_id: str) -> Flight | None: ...

    async def update_status(self, flight_id: str, status: FlightStatus) -> Flight | None: ...

    async def departure_candidates(self, now: datetime) -> list[Flight]: ...

    async def mark_departed_if_active(
        self, flight_id: str, departure_at: datetime, delay_minutes: int
    ) -> Flight | None: ...


class FlightRescheduler(Protocol):
    async def get(self, flight_id: str) -> Flight | None: ...

    async def reschedule(self, flight_id: str, departure_at: datetime) -> Flight | None: ...


class FlightDepartureMarker(Protocol):
    async def execute(self, flight: Flight) -> Flight | None: ...


class SeatLockStore(Protocol):
    """Redis-backed temporary seat locks (implemented in Phase 2)."""


class EventPublisher(Protocol):
    """Fan-out of realtime events (implemented in P1.3)."""

    async def publish(
        self, flight_id: str, event_type: str, payload: dict[str, object]
    ) -> dict[str, object]: ...


class Clock(Protocol):
    def now(self) -> datetime: ...
