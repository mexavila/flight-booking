from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.infrastructure.seed import seed_flights

ADMIN = {"X-Admin-Token": "admin-dev-token"}


async def test_patch_status_updates_flight(api_client: AsyncClient, db_session: AsyncSession) -> None:
    await seed_flights(db_session)
    flights = (await api_client.get("/api/flights")).json()
    fid = next(f["id"] for f in flights if not f["id"].startswith("DEMO-"))
    response = await api_client.patch(
        f"/api/admin/flights/{fid}/status", json={"status": "DELAYED", "delay_minutes": 30}, headers=ADMIN
    )
    assert response.status_code == 200
    assert response.json()["status"] == "DELAYED"
    detail = await api_client.get(f"/api/flights/{fid}")
    assert detail.json()["status"] == "DELAYED"


async def test_patch_status_missing_is_404(api_client: AsyncClient) -> None:
    response = await api_client.patch(
        "/api/admin/flights/nope/status", json={"status": "DELAYED", "delay_minutes": 30}, headers=ADMIN
    )
    assert response.status_code == 404
    assert response.json()["code"] == "NOT_FOUND"


async def test_patch_status_invalid_value_is_422(api_client: AsyncClient) -> None:
    response = await api_client.patch(
        "/api/admin/flights/x/status", json={"status": "NOPE"}, headers=ADMIN
    )
    assert response.status_code == 422
