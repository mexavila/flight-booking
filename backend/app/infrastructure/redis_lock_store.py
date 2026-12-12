"""Redis-backed atomic seat lock store using Lua scripts.

Keys per flight:
- `seat:{flight}:{seat}`   → session_id (SET NX PX)
- `flight:{flight}:locks`  → ZSET seat → expires_at_ms
- `flight:{flight}:booked` → SET of booked seats (rebuilt from DB)
"""

from __future__ import annotations

from typing import Any, cast

from redis.asyncio import Redis

from app.domain.lock_store import (
    LockExpired,
    LockInfo,
    MaxSeatsReached,
    NotOwner,
    SeatAlreadyBooked,
    SeatAlreadyLocked,
)

# KEYS: seat key, locks zset, booked set
# ARGV: session_id, ttl_ms, max_seats, seat, seat_key_prefix, now_ms
_LOCK_LUA = """
if redis.call('SISMEMBER', KEYS[3], ARGV[4]) == 1 then
  return -1
end
if redis.call('EXISTS', KEYS[1]) == 1 then
  return -2
end
local seats = redis.call('ZRANGE', KEYS[2], 0, -1)
local count = 0
for _, s in ipairs(seats) do
  if redis.call('GET', ARGV[5] .. s) == ARGV[1] then
    count = count + 1
  end
end
if count >= tonumber(ARGV[3]) then
  return -3
end
redis.call('SET', KEYS[1], ARGV[1], 'PX', ARGV[2])
local expires = tonumber(ARGV[6]) + tonumber(ARGV[2])
redis.call('ZADD', KEYS[2], expires, ARGV[4])
return expires
"""

# KEYS: seat key, locks zset. ARGV: session_id, seat
_RELEASE_LUA = """
if redis.call('GET', KEYS[1]) ~= ARGV[1] then
  return 0
end
redis.call('DEL', KEYS[1])
redis.call('ZREM', KEYS[2], ARGV[2])
return 1
"""


def seat_key(flight_id: str, seat: str) -> str:
    return f"seat:{flight_id}:{seat}"


def seat_prefix(flight_id: str) -> str:
    return f"seat:{flight_id}:"


def locks_key(flight_id: str) -> str:
    return f"flight:{flight_id}:locks"


def booked_key(flight_id: str) -> str:
    return f"flight:{flight_id}:booked"


class RedisSeatLockStore:
    """Atomic seat locks backed by Redis. The client must use decode_responses=True."""

    def __init__(self, redis: Redis, max_seats_per_session: int = 4) -> None:
        self._redis: Any = redis
        self._max = max_seats_per_session

    async def is_booked(self, flight_id: str, seat: str) -> bool:
        return bool(await self._redis.sismember(booked_key(flight_id), seat))

    async def active_locks(self, flight_id: str, now_ms: int) -> list[LockInfo]:
        members: list[str] = await self._redis.zrangebyscore(
            locks_key(flight_id), now_ms + 1, "+inf"
        )
        infos: list[LockInfo] = []
        for seat in members:
            score = await self._redis.zscore(locks_key(flight_id), seat)
            owner = await self._redis.get(seat_key(flight_id, seat))
            if owner is not None and score is not None:
                infos.append(
                    LockInfo(seat=seat, session_id=cast(str, owner), expires_at_ms=int(score))
                )
        return infos

    async def locked_seats_by_session(
        self, flight_id: str, session_id: str, now_ms: int
    ) -> list[str]:
        locks = await self.active_locks(flight_id, now_ms)
        return [info.seat for info in locks if info.session_id == session_id]

    async def lock(
        self, flight_id: str, seat: str, session_id: str, ttl_ms: int, now_ms: int
    ) -> int:
        result = await self._redis.eval(
            _LOCK_LUA,
            3,
            seat_key(flight_id, seat),
            locks_key(flight_id),
            booked_key(flight_id),
            session_id,
            ttl_ms,
            self._max,
            seat,
            seat_prefix(flight_id),
            now_ms,
        )
        code = int(result)
        if code == -1:
            raise SeatAlreadyBooked("El asiento ya está reservado")
        if code == -2:
            raise SeatAlreadyLocked("El asiento ya está bloqueado")
        if code == -3:
            raise MaxSeatsReached("Máximo de asientos bloqueados alcanzado")
        return code

    async def release(self, flight_id: str, seat: str, session_id: str) -> None:
        result = await self._redis.eval(
            _RELEASE_LUA, 2, seat_key(flight_id, seat), locks_key(flight_id), session_id, seat
        )
        if int(result) == 0:
            raise NotOwner("No eres el dueño de este bloqueo")

    async def book(self, flight_id: str, seats: list[str]) -> None:
        if not seats:
            return
        pipe = self._redis.pipeline()
        for seat in seats:
            pipe.sadd(booked_key(flight_id), seat)
            pipe.delete(seat_key(flight_id, seat))
            pipe.zrem(locks_key(flight_id), seat)
        await pipe.execute()

    async def rebuild_booked(self, flight_id: str, seats: list[str]) -> None:
        await self._redis.delete(booked_key(flight_id))
        if seats:
            await self._redis.sadd(booked_key(flight_id), *seats)

    async def expired_locks(self, flight_id: str, now_ms: int) -> list[str]:
        """Seats whose ZSET score is in the past (sweeper candidates)."""
        members: list[str] = await self._redis.zrangebyscore(
            locks_key(flight_id), "-inf", now_ms
        )
        return list(members)

    async def clear_lock_index(self, flight_id: str, seat: str) -> None:
        """Remove a seat from the index after its TTL key already vanished."""
        await self._redis.zrem(locks_key(flight_id), seat)

    async def assert_owned(self, flight_id: str, seats: list[str], session_id: str) -> None:
        for seat in seats:
            owner = await self._redis.get(seat_key(flight_id, seat))
            if owner != session_id:
                raise LockExpired("El bloqueo del asiento expiró")

    async def release_any(self, flight_id: str, seat: str) -> bool:
        """Admin: delete the lock without an owner check."""
        deleted = int(await self._redis.delete(seat_key(flight_id, seat)))
        await self._redis.zrem(locks_key(flight_id), seat)
        return bool(deleted)

    async def clear_all_locks(self, flight_id: str) -> list[str]:
        """Admin reset: drop every seat key + the index, returning the cleared seats."""
        seats: list[str] = list(await self._redis.zrange(locks_key(flight_id), 0, -1))
        pipe = self._redis.pipeline()
        for seat in seats:
            pipe.delete(seat_key(flight_id, seat))
        pipe.delete(locks_key(flight_id))
        await pipe.execute()
        return seats
