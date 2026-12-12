"""Unit tests for UpdateFlightStatus with a fake repository and fake broker."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from app.application.update_flight_status import UpdateFlightStatus
from app.domain.errors import NotFound
from app.domain.flights import Flight, FlightStatus


def _flight(status: FlightStatus = FlightStatus.SCHEDULED) -> Flight:
    return Flight(
        id="f1",
        origin="BOG",
        destination="MDE",
        departure_at=datetime(2026, 1, 2, 6, 0, tzinfo=UTC),
        price=189000,
        status=status,
        seat_rows=30,
        seat_cols="ABCDEF",
    )


class FakeRepo:
    def __init__(self, existing: Flight | None) -> None:
        self._existing = existing

    async def search(self, *_a: object) -> list[Flight]:
        return []

    async def get(self, _id: str) -> Flight | None:
        return self._existing

    async def update_status(self, flight_id: str, status: FlightStatus) -> Flight | None:
        if self._existing is None:
            return None
        base = self._existing
        return Flight(
            id=base.id,
            origin=base.origin,
            destination=base.destination,
            departure_at=base.departure_at,
            price=base.price,
            status=status,
            seat_rows=base.seat_rows,
            seat_cols=base.seat_cols,
        )


class FakeBroker:
    def __init__(self) -> None:
        self.events: list[tuple[str, dict[str, object]]] = []

    async def publish_global(self, event_type: str, payload: dict[str, object]) -> None:
        self.events.append((event_type, payload))


async def test_update_status_publishes_flight_updated() -> None:
    broker = FakeBroker()
    flight = await UpdateFlightStatus(FakeRepo(_flight()), broker).execute(  # type: ignore[arg-type]
        "f1", FlightStatus.DELAYED
    )
    assert flight.status is FlightStatus.DELAYED
    assert broker.events and broker.events[0][0] == "flight.updated"
    assert broker.events[0][1]["status"] == "DELAYED"


async def test_update_status_missing_flight_raises_not_found() -> None:
    broker = FakeBroker()
    with pytest.raises(NotFound):
        await UpdateFlightStatus(FakeRepo(None), broker).execute("nope", FlightStatus.DELAYED)  # type: ignore[arg-type]
    assert broker.events == []
