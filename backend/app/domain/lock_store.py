"""Seat lock store port (Redis-backed, atomic)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol


class LockError(Exception):
    """Base class for lock-related business errors."""

    code = "LOCK_ERROR"

    def __init__(self, message: str) -> None:
        self.message = message
        super().__init__(message)


class SeatAlreadyLocked(LockError):
    code = "SEAT_LOCKED"


class SeatAlreadyBooked(LockError):
    code = "SEAT_BOOKED"


class NotOwner(LockError):
    code = "NOT_OWNER"


class MaxSeatsReached(LockError):
    code = "MAX_SEATS"


class LockExpired(LockError):
    code = "LOCK_EXPIRED"


@dataclass(frozen=True)
class LockInfo:
    seat: str
    session_id: str
    expires_at_ms: int


class SeatLockStore(Protocol):
    async def is_booked(self, flight_id: str, seat: str) -> bool: ...

    async def active_locks(self, flight_id: str, now_ms: int) -> list[LockInfo]: ...

    async def locked_seats_by_session(
        self, flight_id: str, session_id: str, now_ms: int
    ) -> list[str]: ...

    async def lock(
        self, flight_id: str, seat: str, session_id: str, ttl_ms: int, now_ms: int
    ) -> int:
        """Returns expires_at_ms. Raises SeatAlreadyBooked/SeatAlreadyLocked/MaxSeatsReached."""
        ...

    async def release(self, flight_id: str, seat: str, session_id: str) -> None:
        """Raises NotOwner when the caller does not own the lock."""
        ...

    async def book(self, flight_id: str, seats: list[str]) -> None: ...

    async def rebuild_booked(self, flight_id: str, seats: list[str]) -> None: ...

    async def expired_locks(self, flight_id: str, now_ms: int) -> list[str]: ...

    async def clear_lock_index(self, flight_id: str, seat: str) -> None: ...

    async def assert_owned(self, flight_id: str, seats: list[str], session_id: str) -> None:
        """Raise LockExpired when any seat is no longer locked by this session."""
        ...

    async def release_any(self, flight_id: str, seat: str) -> bool:
        """Admin: release a seat regardless of owner. True when a lock was removed."""
        ...

    async def clear_all_locks(self, flight_id: str) -> list[str]:
        """Admin reset: remove every lock/index entry of the flight. Returns the seats."""
        ...
