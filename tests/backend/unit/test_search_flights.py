"""Unit tests for the search use case using a fake repository."""

from __future__ import annotations

from datetime import UTC, date, datetime

import pytest

from app.application.get_flight import GetFlight
from app.application.search_flights import SearchFlights
from app.domain.errors import NotFound
from app.domain.flights import Flight, FlightStatus


class FakeFlightRepository:
    def __init__(self, flights: list[Flight]) -> None:
        self._flights = flights
        self.last_args: tuple[str | None, str | None, date | None] = (None, None, None)

    async def search(
        self, origin: str | None, destination: str | None, day: date | None
    ) -> list[Flight]:
        self.last_args = (origin, destination, day)
        return self._flights

    async def get(self, flight_id: str) -> Flight | None:
        return next((f for f in self._flights if f.id == flight_id), None)

    async def update_status(self, flight_id: str, status: FlightStatus) -> Flight | None:
        return None


def _flight() -> Flight:
    return Flight(
        id="f1",
        origin="BOG",
        destination="MDE",
        departure_at=datetime(2026, 1, 2, 6, 0, tzinfo=UTC),
        price=189000,
        status=FlightStatus.SCHEDULED,
        seat_rows=30,
        seat_cols="ABCDEF",
    )


async def test_search_uppercases_origin_and_destination() -> None:
    repo = FakeFlightRepository([_flight()])
    await SearchFlights(repo).execute("bog", "mde", None)
    assert repo.last_args[0] == "BOG"
    assert repo.last_args[1] == "MDE"


async def test_get_flight_returns_flight() -> None:
    repo = FakeFlightRepository([_flight()])
    flight = await GetFlight(repo).execute("f1")
    assert flight.id == "f1"


async def test_get_flight_missing_raises_not_found() -> None:
    repo = FakeFlightRepository([])
    with pytest.raises(NotFound):
        await GetFlight(repo).execute("missing")
