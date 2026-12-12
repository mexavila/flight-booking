"""Tests for the Redis rate limiter and its 429 behaviour on the lock endpoint."""

from __future__ import annotations

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.infrastructure.rate_limiter import RateLimited, RateLimiter
from app.infrastructure.seed import seed_flights


async def test_limiter_allows_up_to_limit(fake_redis) -> None:
    limiter = RateLimiter(fake_redis, limit=3, window_seconds=60)
    for _ in range(3):
        await limiter.check("k")  # no raise


async def test_limiter_raises_after_limit(fake_redis) -> None:
    limiter = RateLimiter(fake_redis, limit=2, window_seconds=60)
    await limiter.check("k")
    await limiter.check("k")
    with pytest.raises(RateLimited):
        await limiter.check("k")


async def test_limiter_is_per_key(fake_redis) -> None:
    limiter = RateLimiter(fake_redis, limit=1, window_seconds=60)
    await limiter.check("a")
    await limiter.check("b")  # different key, allowed
    with pytest.raises(RateLimited):
        await limiter.check("a")


async def test_lock_endpoint_returns_429_when_limited(
    api_client: AsyncClient, db_session: AsyncSession
) -> None:
    await seed_flights(db_session)
    flights = (await api_client.get("/api/flights")).json()
    fid = next(f["id"] for f in flights if not f["id"].startswith("DEMO-"))
    headers = {"X-Session-Id": "hammer"}
    # The limiter allows 30/min; a 31st lock attempt within the window is rate limited.
    responses = [
        await api_client.post(f"/api/flights/{fid}/seats/1A/lock", headers=headers) for _ in range(31)
    ]
    assert responses[-1].status_code == 429
    assert responses[-1].json()["code"] == "RATE_LIMITED"
