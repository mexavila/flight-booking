"""Shared pytest fixtures for backend tests (SQLite + fakeredis, no Docker required)."""

from collections.abc import AsyncIterator

import fakeredis.aioredis
import pytest
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

from app.infrastructure import models  # noqa: F401  (register tables)
from app.infrastructure.db import Base


@pytest.fixture
async def db_session() -> AsyncIterator[AsyncSession]:
    """Isolated in-memory SQLite database per test (schema via create_all)."""
    engine = create_async_engine(
        "sqlite+aiosqlite://",
        poolclass=StaticPool,
        connect_args={"check_same_thread": False},
    )
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    async with factory() as session:
        yield session
    await engine.dispose()


@pytest.fixture
async def redis_client() -> AsyncIterator[fakeredis.aioredis.FakeRedis]:
    """Fresh fakeredis instance per test (Lua supported via lupa)."""
    client = fakeredis.aioredis.FakeRedis()
    yield client
    await client.aclose()
