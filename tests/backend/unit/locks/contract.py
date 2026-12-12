"""Shared contract suite for SeatLockStore implementations (fake and Redis).

Both the fake store and the fakeredis-backed Lua store must pass every case, so the
adapters are interchangeable (Liskov). Each implementation is plugged in via a fixture.
"""

from __future__ import annotations

import asyncio

import pytest

from app.domain.lock_store import (
    LockExpired,
    MaxSeatsReached,
    NotOwner,
    SeatAlreadyBooked,
    SeatAlreadyLocked,
)
from app.infrastructure.sweeper import epoch_ms

FLIGHT = "f1"
TTL = 5000


class LockStoreContract:
    """Mixin: subclass sets `make_store()` and uses the `store` fixture."""

    @pytest.fixture
    async def store(self):
        raise NotImplementedError

    async def test_lock_then_active_returns_lock(self, store) -> None:
        await store.lock(FLIGHT, "1A", "sess-a", TTL, now_ms=1000)
        locks = await store.active_locks(FLIGHT, now_ms=2000)
        assert [(lock.seat, lock.session_id) for lock in locks] == [("1A", "sess-a")]

    async def test_second_lock_by_another_session_is_rejected(self, store) -> None:
        await store.lock(FLIGHT, "1A", "sess-a", TTL, now_ms=1000)
        with pytest.raises(SeatAlreadyLocked):
            await store.lock(FLIGHT, "1A", "sess-b", TTL, now_ms=1000)

    async def test_lock_a_booked_seat_is_rejected(self, store) -> None:
        await store.book(FLIGHT, ["2B"])
        with pytest.raises(SeatAlreadyBooked):
            await store.lock(FLIGHT, "2B", "sess-a", TTL, now_ms=1000)

    async def test_max_seats_per_session(self, store) -> None:
        for seat in ["1A", "1B", "1C", "1D"]:
            await store.lock(FLIGHT, seat, "sess-a", TTL, now_ms=1000)
        with pytest.raises(MaxSeatsReached):
            await store.lock(FLIGHT, "1E", "sess-a", TTL, now_ms=1000)

    async def test_release_by_owner_frees_the_seat(self, store) -> None:
        await store.lock(FLIGHT, "1A", "sess-a", TTL, now_ms=1000)
        await store.release(FLIGHT, "1A", "sess-a")
        assert await store.active_locks(FLIGHT, now_ms=2000) == []

    async def test_release_by_non_owner_raises(self, store) -> None:
        await store.lock(FLIGHT, "1A", "sess-a", TTL, now_ms=1000)
        with pytest.raises(NotOwner):
            await store.release(FLIGHT, "1A", "sess-b")
        assert len(await store.active_locks(FLIGHT, now_ms=2000)) == 1

    async def test_expired_locks_are_not_active(self, store) -> None:
        await store.lock(FLIGHT, "1A", "sess-a", TTL, now_ms=1000)
        assert await store.active_locks(FLIGHT, now_ms=1000 + TTL + 1) == []

    async def test_expired_locks_are_listed_for_sweeper(self, store) -> None:
        await store.lock(FLIGHT, "1A", "sess-a", TTL, now_ms=1000)
        expired = await store.expired_locks(FLIGHT, now_ms=1000 + TTL + 1)
        assert expired == ["1A"]

    async def test_book_marks_seat_booked_and_clears_lock(self, store) -> None:
        await store.lock(FLIGHT, "3C", "sess-a", TTL, now_ms=1000)
        await store.book(FLIGHT, ["3C"])
        assert await store.is_booked(FLIGHT, "3C") is True
        assert await store.active_locks(FLIGHT, now_ms=2000) == []

    async def test_locked_seats_by_session(self, store) -> None:
        await store.lock(FLIGHT, "1A", "sess-a", TTL, now_ms=1000)
        await store.lock(FLIGHT, "1B", "sess-b", TTL, now_ms=1000)
        assert await store.locked_seats_by_session(FLIGHT, "sess-a", now_ms=2000) == ["1A"]

    async def test_rebuild_booked_replaces_set(self, store) -> None:
        await store.book(FLIGHT, ["1A", "1B"])
        await store.rebuild_booked(FLIGHT, ["2A"])
        assert await store.is_booked(FLIGHT, "2A") is True
        assert await store.is_booked(FLIGHT, "1A") is False

    async def test_assert_owned_passes_for_owner(self, store) -> None:
        await store.lock(FLIGHT, "1A", "sess-a", TTL, now_ms=epoch_ms())
        await store.assert_owned(FLIGHT, ["1A"], "sess-a")

    async def test_assert_owned_raises_for_other_session(self, store) -> None:
        await store.lock(FLIGHT, "1A", "sess-a", TTL, now_ms=epoch_ms())
        with pytest.raises(LockExpired):
            await store.assert_owned(FLIGHT, ["1A"], "sess-b")

    async def test_expired_lock_cannot_be_asserted(self, store) -> None:
        await store.lock(FLIGHT, "1A", "sess-a", ttl_ms=1, now_ms=epoch_ms())
        await asyncio.sleep(0.05)
        with pytest.raises(LockExpired):
            await store.assert_owned(FLIGHT, ["1A"], "sess-a")
