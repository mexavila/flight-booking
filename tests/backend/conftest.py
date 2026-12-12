"""Shared pytest fixtures for backend tests (SQLite + fakeredis, no Docker required)."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import UTC, datetime

import fakeredis.aioredis
import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

from app.infrastructure import models  # noqa: F401  (register tables)
from app.infrastructure.db import Base, get_session
from app.infrastructure.redis_lock_store import RedisSeatLockStore


@dataclass
class FakeClock:
    current: datetime

    def now(self) -> datetime:
        return self.current

    def set(self, value: datetime) -> None:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("FakeClock requires a timezone-aware datetime")
        self.current = value.astimezone(UTC)


@pytest.fixture
def fake_clock() -> FakeClock:
    return FakeClock(datetime(2026, 12, 12, tzinfo=UTC))


@pytest.fixture
def no_background_lifespan():
    @asynccontextmanager
    async def _lifespan(_app):
        yield

    return _lifespan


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
    client = fakeredis.aioredis.FakeRedis(decode_responses=True)
    yield client
    await client.aclose()


@pytest.fixture
async def fake_redis() -> AsyncIterator[fakeredis.aioredis.FakeRedis]:
    """Alias kept for readable test dependencies."""
    client = fakeredis.aioredis.FakeRedis(decode_responses=True)
    yield client
    await client.aclose()


@pytest.fixture
def lock_store(fake_redis: fakeredis.aioredis.FakeRedis) -> RedisSeatLockStore:
    return RedisSeatLockStore(fake_redis, max_seats_per_session=4)


@pytest.fixture
async def api_client(db_session: AsyncSession) -> AsyncIterator[AsyncClient]:
    """AsyncClient bound to the app with the test DB session and a fakeredis broker."""
    from app.api.deps import get_broker, get_lock_store, get_rate_limiter
    from app.infrastructure.rate_limiter import RateLimiter
    from app.infrastructure.redis_broker import RedisEventBroker
    from app.main import create_app

    app = create_app()
    fake = fakeredis.aioredis.FakeRedis(decode_responses=True)
    store = RedisSeatLockStore(fake, max_seats_per_session=4)
    limiter = RateLimiter(fake, limit=30, window_seconds=60)

    async def _override() -> AsyncIterator[AsyncSession]:
        yield db_session

    def _broker() -> RedisEventBroker:
        return RedisEventBroker(fake)

    def _store() -> RedisSeatLockStore:
        return store

    def _limiter() -> RateLimiter:
        return limiter

    app.dependency_overrides[get_session] = _override
    app.dependency_overrides[get_broker] = _broker
    app.dependency_overrides[get_lock_store] = _store
    app.dependency_overrides[get_rate_limiter] = _limiter
    # App-wide simulator bound to THIS test's db + fakeredis (no real Postgres).
    from app.application.admin.simulate import DemandSimulator
    from app.application.admin.use_cases import AdminBookSeats, AdminLockSeats
    from app.infrastructure.booking_repository import SqlBookingRepository
    from app.infrastructure.flight_repository import SqlFlightRepository

    flights_repo = SqlFlightRepository(db_session)
    bookings_repo = SqlBookingRepository(db_session)
    broker = RedisEventBroker(fake)
    app.state.redis = fake
    app.state.simulator = DemandSimulator(
        flights_repo,  # type: ignore[arg-type]
        AdminBookSeats(flights_repo, bookings_repo, store, broker),  # type: ignore[arg-type]
        AdminLockSeats(flights_repo, bookings_repo, store, broker),  # type: ignore[arg-type]
    )
    app.state.sweeper = None
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        yield client
    await app.state.simulator.stop_all()
    app.dependency_overrides.clear()
    await fake.aclose()
