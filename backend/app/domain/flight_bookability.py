"""Departure-aware policy for flight booking operations."""

from app.domain.flights import Flight, FlightStatus
from app.domain.ports import Clock, FlightDepartureMarker
from app.domain.seat_errors import FlightDepartedError, FlightNotBookableError


class EnsureFlightBookable:
    def __init__(
        self, clock: Clock, departure_marker: FlightDepartureMarker | None
    ) -> None:
        self._clock = clock
        self._departure_marker = departure_marker

    async def execute(
        self, flight: Flight, *, allow_inactive_status: bool = False
    ) -> Flight:
        now = self._clock.now()
        if flight.is_departed(now):
            if flight.status is not FlightStatus.DEPARTED:
                if self._departure_marker is None:
                    raise RuntimeError("departure marker is required for a due flight")
                current = await self._departure_marker.execute(flight)
                if current is not None:
                    flight = current
            if flight.is_departed(now):
                raise FlightDepartedError("Este vuelo ya salió")
        if not allow_inactive_status and not flight.status.bookable:
            raise FlightNotBookableError("El vuelo no admite reservas")
        return flight
