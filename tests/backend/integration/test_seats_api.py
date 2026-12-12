"""Integration: GET /api/flights/{id}/seats snapshot."""

from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.infrastructure.seed import seed_flights


async def test_seat_map_returns_full_snapshot(api_client: AsyncClient, db_session: AsyncSession) -> None:
    await seed_flights(db_session)
    flights = (await api_client.get("/api/flights")).json()
    fid = flights[0]["id"]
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
