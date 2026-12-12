"""Redis sliding-window rate limiter (fixed window via INCR + EXPIRE)."""

from __future__ import annotations

from redis.asyncio import Redis

from app.domain.errors import DomainError


class RateLimited(DomainError):
    code = "RATE_LIMITED"
    status_code = 429


class RateLimiter:
    """Allow at most `limit` actions per `window_seconds` for a given key."""

    def __init__(self, redis: Redis, limit: int = 30, window_seconds: int = 60) -> None:
        self._redis = redis
        self._limit = limit
        self._window = window_seconds

    async def check(self, key: str) -> None:
        """Raise RateLimited when the key exceeded the window budget."""
        bucket = f"ratelimit:{key}"
        count = await self._redis.incr(bucket)
        if count == 1:
            await self._redis.expire(bucket, self._window)
        if count > self._limit:
            raise RateLimited("Demasiadas solicitudes, intenta en unos segundos")
