"""In-memory SeatLockStore for tests (honours the same contract as the Redis adapter)."""

from __future__ import annotations

from datetime import UTC, datetime

from app.domain.lock_store import (
    LockExpired,
    LockInfo,
    MaxSeatsReached,
    NotOwner,
    SeatAlreadyBooked,
    SeatAlreadyLocked,
)


class FakeSeatLockStore:
    def __init__(self, max_seats_per_session: int = 4) -> None:
        self._max = max_seats_per_session
        # (flight, seat) -> (session_id, expires_at_ms)
        self._locks: dict[tuple[str, str], tuple[str, int]] = {}
        self._booked: dict[str, set[str]] = {}

    def _active(self, flight_id: str, now_ms: int) -> dict[str, tuple[str, int]]:
        return {
            seat: (owner, exp)
            for (fid, seat), (owner, exp) in self._locks.items()
            if fid == flight_id and exp > now_ms
        }

    async def is_booked(self, flight_id: str, seat: str) -> bool:
        return seat in self._booked.get(flight_id, set())

    async def active_locks(self, flight_id: str, now_ms: int) -> list[LockInfo]:
        return [
            LockInfo(seat=seat, session_id=owner, expires_at_ms=exp)
            for seat, (owner, exp) in sorted(self._active(flight_id, now_ms).items())
        ]

    async def locked_seats_by_session(
        self, flight_id: str, session_id: str, now_ms: int
    ) -> list[str]:
        return [lock.seat for lock in await self.active_locks(flight_id, now_ms) if lock.session_id == session_id]

    async def lock(
        self, flight_id: str, seat: str, session_id: str, ttl_ms: int, now_ms: int
    ) -> int:
        if await self.is_booked(flight_id, seat):
            raise SeatAlreadyBooked("El asiento ya está reservado")
        existing = self._locks.get((flight_id, seat))
        if existing is not None and existing[1] > now_ms:
            raise SeatAlreadyLocked("El asiento ya está bloqueado")
        mine = [
            s
            for s, (owner, exp) in self._active(flight_id, now_ms).items()
            if owner == session_id
        ]
        if len(mine) >= self._max:
            raise MaxSeatsReached("Máximo de asientos bloqueados alcanzado")
        expires = now_ms + ttl_ms
        self._locks[(flight_id, seat)] = (session_id, expires)
        return expires

    async def release(self, flight_id: str, seat: str, session_id: str) -> None:
        entry = self._locks.get((flight_id, seat))
        if entry is None or entry[0] != session_id:
            raise NotOwner("No eres el dueño de este bloqueo")
        del self._locks[(flight_id, seat)]

    async def book(self, flight_id: str, seats: list[str]) -> None:
        self._booked.setdefault(flight_id, set()).update(seats)
        for seat in seats:
            self._locks.pop((flight_id, seat), None)

    async def rebuild_booked(self, flight_id: str, seats: list[str]) -> None:
        self._booked[flight_id] = set(seats)

    async def expired_locks(self, flight_id: str, now_ms: int) -> list[str]:
        return sorted(
            seat
            for (fid, seat), (_owner, exp) in self._locks.items()
            if fid == flight_id and exp <= now_ms
        )

    async def clear_lock_index(self, flight_id: str, seat: str) -> None:
        self._locks.pop((flight_id, seat), None)

    async def assert_owned(self, flight_id: str, seats: list[str], session_id: str) -> None:
        current = int(datetime.now(UTC).timestamp() * 1000)
        for seat in seats:
            entry = self._locks.get((flight_id, seat))
            if entry is None or entry[0] != session_id or entry[1] <= current:
                raise LockExpired("El bloqueo del asiento expiró")

    async def release_any(self, flight_id: str, seat: str) -> bool:
        return self._locks.pop((flight_id, seat), None) is not None

    async def clear_all_locks(self, flight_id: str) -> list[str]:
        seats = sorted(seat for (fid, seat) in self._locks if fid == flight_id)
        for seat in seats:
            self._locks.pop((flight_id, seat), None)
        return seats
