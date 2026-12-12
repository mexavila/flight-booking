"""P7.6 — simulation endpoints: start/stop/list, validation, events flow, cleanup."""

from __future__ import annotations

import time

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.infrastructure.seed import seed_flights

ADMIN = {"X-Admin-Token": "admin-dev-token"}


async def _flight_id(api_client: AsyncClient, db_session: AsyncSession) -> str:
    await seed_flights(db_session)
    flights = (await api_client.get("/api/flights")).json()
    return next(f["id"] for f in flights if not f["id"].startswith("DEMO-"))


async def _wait_for(predicate, timeout: float = 5.0) -> None:
    import asyncio

    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if await predicate():
            return
        await asyncio.sleep(0.05)
    raise AssertionError("condition not met within timeout")


async def test_start_and_list_simulation(
    api_client: AsyncClient, db_session: AsyncSession
) -> None:
    fid = await _flight_id(api_client, db_session)
    response = await api_client.post(
        f"/api/admin/flights/{fid}/simulate",
        json={"action": "start", "mode": "lock", "interval_ms": 200},
        headers=ADMIN,
    )
    assert response.status_code == 200
    body = response.json()
    assert body["running"] is True
    assert body["mode"] == "lock"

    listing = (await api_client.get("/api/admin/simulations", headers=ADMIN)).json()
    assert any(item["flight_id"] == fid for item in listing)

    await api_client.post(
        f"/api/admin/flights/{fid}/simulate", json={"action": "stop"}, headers=ADMIN
    )


async def test_simulation_produces_locks_then_stop_halts(
    api_client: AsyncClient, db_session: AsyncSession
) -> None:
    fid = await _flight_id(api_client, db_session)
    await api_client.post(
        f"/api/admin/flights/{fid}/simulate",
        json={"action": "start", "mode": "lock", "interval_ms": 200},
        headers=ADMIN,
    )

    async def _has_locks() -> bool:
        occ = (await api_client.get(f"/api/flights/{fid}/occupancy")).json()
        return occ["locked"] > 0

    await _wait_for(_has_locks)

    await api_client.post(
        f"/api/admin/flights/{fid}/simulate", json={"action": "stop"}, headers=ADMIN
    )
    listing = (await api_client.get("/api/admin/simulations", headers=ADMIN)).json()
    assert all(item["flight_id"] != fid for item in listing)


async def test_book_mode_books_seats(
    api_client: AsyncClient, db_session: AsyncSession
) -> None:
    fid = await _flight_id(api_client, db_session)
    await api_client.post(
        f"/api/admin/flights/{fid}/simulate",
        json={"action": "start", "mode": "book", "interval_ms": 200},
        headers=ADMIN,
    )

    async def _has_bookings() -> bool:
        occ = (await api_client.get(f"/api/flights/{fid}/occupancy")).json()
        return occ["booked"] > 0

    try:
        await _wait_for(_has_bookings)
    finally:
        await api_client.post(
            f"/api/admin/flights/{fid}/simulate", json={"action": "stop"}, headers=ADMIN
        )


@pytest.mark.parametrize(
    "body",
    [
        {"action": "nope"},
        {"action": "start", "mode": "nope"},
        {"action": "start", "interval_ms": 10},
        {"action": "start", "interval_ms": 99999},
    ],
)
async def test_invalid_simulation_body_is_422(
    api_client: AsyncClient, db_session: AsyncSession, body: dict
) -> None:
    fid = await _flight_id(api_client, db_session)
    response = await api_client.post(
        f"/api/admin/flights/{fid}/simulate", json=body, headers=ADMIN
    )
    assert response.status_code == 422


async def test_simulation_requires_token(
    api_client: AsyncClient, db_session: AsyncSession
) -> None:
    fid = await _flight_id(api_client, db_session)
    response = await api_client.post(
        f"/api/admin/flights/{fid}/simulate", json={"action": "start"}
    )
    assert response.status_code == 401
    assert (await api_client.get("/api/admin/simulations")).status_code == 401


async def test_unknown_flight_simulation_is_404(api_client: AsyncClient) -> None:
    response = await api_client.post(
        "/api/admin/flights/nope/simulate",
        json={"action": "start", "mode": "book"},
        headers=ADMIN,
    )
    assert response.status_code == 404
