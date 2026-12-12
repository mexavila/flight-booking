"""SQLAlchemy declarative base and async engine/session management."""

from collections.abc import AsyncIterator

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

from app.config import get_settings


class Base(DeclarativeBase):
    pass


_settings = get_settings()

# Pool sized for many concurrent requests behind a single worker. SQLite (tests) uses a
# different pool; the arguments below only apply to real network databases.
_engine_kwargs: dict[str, object] = {"future": True}
if not _settings.database_url.startswith("sqlite"):
    _engine_kwargs.update(
        pool_size=_settings.db_pool_size,
        max_overflow=_settings.db_max_overflow,
        pool_timeout=_settings.db_pool_timeout,
        pool_pre_ping=True,
    )

_engine = create_async_engine(_settings.database_url, **_engine_kwargs)  # type: ignore[arg-type]
_session_factory = async_sessionmaker(_engine, expire_on_commit=False)


async def get_session() -> AsyncIterator[AsyncSession]:
    """FastAPI dependency: one async session per request (unit of work)."""
    async with _session_factory() as session:
        yield session


def session_factory() -> async_sessionmaker[AsyncSession]:
    return _session_factory
