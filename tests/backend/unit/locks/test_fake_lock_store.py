"""Contract suite run against the in-memory fake store."""

from __future__ import annotations

import pytest

from tests.backend.unit.locks.contract import LockStoreContract
from tests.backend.unit.locks.fake_store import FakeSeatLockStore


class TestFakeSeatLockStore(LockStoreContract):
    @pytest.fixture
    async def store(self):
        return FakeSeatLockStore()
