"""Contract suite run against the Redis (fakeredis) Lua-backed store."""

from __future__ import annotations

import pytest

from app.infrastructure.redis_lock_store import RedisSeatLockStore
from tests.backend.unit.locks.contract import LockStoreContract


class TestRedisSeatLockStore(LockStoreContract):
    @pytest.fixture
    async def store(self, redis_client):
        return RedisSeatLockStore(redis_client, max_seats_per_session=4)
