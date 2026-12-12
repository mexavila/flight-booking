"""Redis client factory (shared by broker, lock store, WS manager)."""

from __future__ import annotations

from redis.asyncio import Redis, from_url

from app.config import get_settings


def create_redis() -> Redis:
    return from_url(get_settings().redis_url, decode_responses=True)
