"""Unit + integration tests for occupancy counting."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.application.get_occupancy import compute_occupancy
from app.domain.errors import NotFound
from app.domain.flights import Flight, FlightStatus
from app.infrastructure.seed import seed_flights
from tests.backend.unit.locks.fake_store import FakeSeatLockStore


class Repo:
    def __init__(self, flight: Flight | None) -> None:
        self._flight = flight

    async def search(self, *_a: object) -> list[Flight]:
        return []

    async def get(self, _id: str) -> Flight | None:
        return self._flight

    async def update_status(self, _id: str, _s: FlightStatus) -> Flight | None:
        return None


def _flight() -> Flight:
    return Flight(
        id="f1",
        origin="BOG",
        destination="MDE",
        departure_at=datetime(2026, 1, 3, tzinfo=UTC),
        price=100,
        status=FlightStatus.SCHEDULED,
        seat_rows=2,
        seat_cols="AB",
    )


def _booked(seats: list[str]):
    async def _provider(_fid: str) -> list[str]:
        return seats

    return _provider


async def test_occupancy_counts_locked_and_booked() -> None:
    store = FakeSeatLockStore()
    now = int(datetime.now(UTC).timestamp() * 1000)
    await store.lock("f1", "1A", "me", 60_000, now)
    result = await compute_occupancy("f1", 4, store, _booked(["2B"]))
    assert (result.available, result.locked, result.booked, result.total) == (2, 1, 1, 4)


async def test_occupancy_does_not_double_count_booked_under_lock() -> None:
    store = FakeSeatLockStore()
    now = int(datetime.now(UTC).timestamp() * 1000)
    await store.lock("f1", "1A", "me", 60_000, now)
    result = await compute_occupancy("f1", 4, store, _booked(["1A"]))
    assert result.locked == 0
    assert result.booked == 1
    assert result.available == 3


async def test_get_occupancy_unknown_flight_raises() -> None:
    from app.application.get_occupancy import GetOccupancy

    with pytest.raises(NotFound):
        await GetOccupancy(Repo(None), FakeSeatLockStore(), _booked([])).execute("nope")  # type: ignore[arg-type]


async def test_occupancy_endpoint(api_client: AsyncClient, db_session: AsyncSession) -> None:
    await seed_flights(db_session)
    flights = (await api_client.get("/api/flights")).json()
    fid = next(f["id"] for f in flights if not f["id"].startswith("DEMO-"))
    response = await api_client.get(f"/api/flights/{fid}/occupancy")
    assert response.status_code == 200
    assert response.json()["booked"] == 0
    assert response.json()["available"] == response.json()["total"]


async def test_occupancy_endpoint_counts_a_lock(
    api_client: AsyncClient, db_session: AsyncSession
) -> None:
    await seed_flights(db_session)
    flights = (await api_client.get("/api/flights")).json()
    fid = next(f["id"] for f in flights if not f["id"].startswith("DEMO-"))
    await api_client.post(f"/api/flights/{fid}/seats/1A/lock", headers={"X-Session-Id": "s"})
    body = (await api_client.get(f"/api/flights/{fid}/occupancy")).json()
    assert body["locked"] == 1
    assert body["available"] == body["total"] - 1


async def test_occupancy_endpoint_404(api_client: AsyncClient) -> None:
    response = await api_client.get("/api/flights/nope/occupancy")
    assert response.status_code == 404
