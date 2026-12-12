"""P7.1 â€” the real admin router is protected by the token."""

from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.infrastructure.seed import seed_flights

ADMIN = {"X-Admin-Token": "admin-dev-token"}


async def _flight_id(api_client: AsyncClient, db_session: AsyncSession) -> str:
    await seed_flights(db_session)
    flights = (await api_client.get("/api/flights")).json()
    return next(f["id"] for f in flights if not f["id"].startswith("DEMO-"))


async def test_admin_route_without_token_is_401(
    api_client: AsyncClient, db_session: AsyncSession
) -> None:
    fid = await _flight_id(api_client, db_session)
    response = await api_client.patch(f"/api/admin/flights/{fid}/status", json={"status": "DELAYED", "delay_minutes": 30})
    assert response.status_code == 401
    assert response.json()["code"] == "ADMIN_UNAUTHORIZED"


async def test_admin_route_with_wrong_token_is_401(
    api_client: AsyncClient, db_session: AsyncSession
) -> None:
    fid = await _flight_id(api_client, db_session)
    response = await api_client.patch(
        f"/api/admin/flights/{fid}/status",
        json={"status": "DELAYED", "delay_minutes": 30},
        headers={"X-Admin-Token": "wrong"},
    )
    assert response.status_code == 401


async def test_admin_route_with_token_is_200(
    api_client: AsyncClient, db_session: AsyncSession
) -> None:
    fid = await _flight_id(api_client, db_session)
    response = await api_client.patch(
        f"/api/admin/flights/{fid}/status", json={"status": "DELAYED", "delay_minutes": 30}, headers=ADMIN
    )
    assert response.status_code == 200
    assert response.json()["status"] == "DELAYED"


async def test_public_routes_stay_anonymous(api_client: AsyncClient) -> None:
    """The guard must not leak into public endpoints."""
    assert (await api_client.get("/api/flights")).status_code == 200


async def test_admin_disabled_returns_404(api_client: AsyncClient, db_session: AsyncSession) -> None:
    fid = await _flight_id(api_client, db_session)
    settings = get_settings()
    original = settings.admin_enabled
    settings.admin_enabled = False
    try:
        response = await api_client.patch(
            f"/api/admin/flights/{fid}/status", json={"status": "DELAYED", "delay_minutes": 30}, headers=ADMIN
        )
    finally:
        settings.admin_enabled = original
    assert response.status_code == 404
