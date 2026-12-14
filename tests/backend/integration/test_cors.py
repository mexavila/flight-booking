"""Preflight CORS: browsers opening the SPA from 127.0.0.1 must be able to call the API."""

import fakeredis.aioredis
import pytest
from httpx import ASGITransport, AsyncClient, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.infrastructure.db import get_session

ALLOWED_HEADERS = "x-session-id,content-type"


def _make_client(db_session: AsyncSession) -> AsyncClient:
    from app.main import create_app

    app = create_app()
    app.state.redis = fakeredis.aioredis.FakeRedis(decode_responses=True)

    async def _override() -> AsyncSession:
        yield db_session

    app.dependency_overrides[get_session] = _override
    return AsyncClient(transport=ASGITransport(app=app), base_url="http://test")


async def _preflight(client: AsyncClient, origin: str) -> Response:
    return await client.options(
        "/api/flights",
        headers={
            "Origin": origin,
            "Access-Control-Request-Method": "GET",
            "Access-Control-Request-Headers": ALLOWED_HEADERS,
        },
    )


@pytest.mark.parametrize(
    "origin",
    ["http://localhost:5173", "http://127.0.0.1:5173", "http://[::1]:5173"],
)
async def test_preflight_allows_localhost_and_loopback_origins(
    origin: str, db_session: AsyncSession
) -> None:
    async with _make_client(db_session) as client:
        response = await _preflight(client, origin)

    assert response.status_code == 200, response.text
    assert response.headers["access-control-allow-origin"] == origin


async def test_actual_request_carries_cors_header_for_127_origin(
    db_session: AsyncSession,
) -> None:
    async with _make_client(db_session) as client:
        response = await client.get(
            "/api/flights", headers={"Origin": "http://127.0.0.1:5173"}
        )

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "http://127.0.0.1:5173"


async def test_foreign_origin_is_not_granted(db_session: AsyncSession) -> None:
    async with _make_client(db_session) as client:
        response = await _preflight(client, "http://evil.example.com")

    assert response.status_code == 400
    assert "access-control-allow-origin" not in response.headers
