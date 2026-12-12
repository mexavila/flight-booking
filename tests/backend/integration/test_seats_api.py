"""Integration: GET /api/flights/{id}/seats snapshot."""

from datetime import UTC, datetime, timedelta

from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.infrastructure.models import FlightModel
from app.infrastructure.seed import seed_flights


async def test_seat_map_returns_full_snapshot(api_client: AsyncClient, db_session: AsyncSession) -> None:
    await seed_flights(db_session)
    flights = (await api_client.get("/api/flights")).json()
    fid = next(f["id"] for f in flights if not f["id"].startswith("DEMO-"))
    response = await api_client.get(f"/api/flights/{fid}/seats")
    assert response.status_code == 200
    body = response.json()
    assert len(body["seats"]) == body["occupancy"]["total"]
    assert body["occupancy"] == {"available": body["occupancy"]["total"], "locked": 0, "booked": 0, "total": body["occupancy"]["total"]}
    assert body["seats"][0]["seat"] == "1A"
    assert body["seats"][0]["state"] == "AVAILABLE"


async def test_seat_map_unknown_flight_is_404(api_client: AsyncClient) -> None:
    response = await api_client.get("/api/flights/nope/seats")
    assert response.status_code == 404
    assert response.json()["code"] == "NOT_FOUND"


async def test_lock_after_departure_is_409_and_lazily_flips_status(
    api_client: AsyncClient, db_session: AsyncSession
) -> None:
    await seed_flights(db_session)
    flights = (await api_client.get("/api/flights")).json()
    flight = next(f for f in flights if not f["id"].startswith("DEMO-"))
    model = await db_session.get(FlightModel, flight["id"])
    assert model is not None
    model.departure_at = datetime.now(UTC) - timedelta(seconds=1)
    await db_session.commit()

    response = await api_client.post(
        f"/api/flights/{flight['id']}/seats/1A/lock", headers={"X-Session-Id": "sess-a"}
    )

    assert response.status_code == 409
    assert response.json()["code"] == "FLIGHT_DEPARTED"
    await db_session.refresh(model)
    assert model.status == "DEPARTED"


async def test_release_after_departure_is_204(
    api_client: AsyncClient, db_session: AsyncSession
) -> None:
    await seed_flights(db_session)
    flights = (await api_client.get("/api/flights")).json()
    flight = next(f for f in flights if not f["id"].startswith("DEMO-"))
    headers = {"X-Session-Id": "sess-a"}
    lock = await api_client.post(f"/api/flights/{flight['id']}/seats/1A/lock", headers=headers)
    assert lock.status_code == 200
    model = await db_session.get(FlightModel, flight["id"])
    assert model is not None
    model.departure_at = datetime.now(UTC) - timedelta(seconds=1)
    await db_session.commit()

    response = await api_client.delete(
        f"/api/flights/{flight['id']}/seats/1A/lock", headers=headers
    )

    assert response.status_code == 204
