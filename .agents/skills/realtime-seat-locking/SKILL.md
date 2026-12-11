---
name: realtime-seat-locking
description: Use for anything touching seat lock/release/confirm, TTL expiry, double-booking prevention, or realtime events.
---
# Skill: realtime-seat-locking

## Seat states
`AVAILABLE → LOCKED (by session, TTL) → BOOKED (permanent)`; `LOCKED → AVAILABLE` on manual release or TTL expiry.

## Mechanism (do exactly this)
**Redis (fast, atomic, TTL):**
- `seat:{flight}:{seat}` = `session_id`, set with `SET NX PX <LOCK_TTL_MS>` (default 7 min).
- `flight:{id}:locks` ZSET (member=seat, score=expires_at_ms) → for expiry sweeper + counters.
- `flight:{id}:booked` SET → booked seats cache (rebuilt from Postgres on startup).
- Lock, release (owner check) and "lock if not booked" are **Lua scripts** → atomic.

**Postgres (truth):** tables `bookings` (code UNIQUE) and `booking_seats` with `UNIQUE (flight_id, seat_number)`.
Confirm flow, in one DB transaction:
1. Verify each seat's Redis lock value == caller `session_id` (else `LockExpired 410`).
2. Mock payment (always OK unless card `4000 0000 0000 0002` → declined).
3. `INSERT bookings` + `booking_seats` → `IntegrityError` ⇒ `409 SEAT_BOOKED` (last line of defense).
4. After commit: `SADD booked`, `DEL` lock, publish `seat.booked`, generate unique code (e.g. `FB-` + 6 base32 chars).

**Sweeper** (background task in lifespan, every 1s): `ZRANGEBYSCORE locks -inf now` → for each, confirm key is gone → `ZREM` + publish `seat.released {reason:"expired"}`. Do NOT rely on keyspace notifications alone.

**Fan-out:** every state change → `PUBLISH flight:{id}` (Redis pub/sub); each API instance forwards to its local WS clients. Per-flight monotonic `seq` (Redis `INCR`) in every event.

## Rules
- Max 4 seats locked per session. Clicking your own locked seat releases it.
- Never trust the client for ownership: always compare `X-Session-Id` server-side.
- A lock never overrides a booking. Check booked set inside the Lua script.
- Every change publishes exactly one event, after the state change succeeded.
- On WS connect send a **snapshot** (seat states + occupancy + current `seq`), then stream deltas.

## Required tests (`/tests/backend/concurrency`)
1. 50 concurrent `lock` calls on one seat via `asyncio.gather` → exactly 1 success, 49 × 409.
2. Two sessions confirm the same seat → exactly 1 booking row.
3. Lock expiry → seat becomes available and `seat.released(expired)` is emitted (use short TTL fixture).
4. Release by non-owner → 403/409, state unchanged.
5. Confirm after expiry → 410.
6. Event order: `seq` strictly increasing per flight.

## Troubleshooting
- Flaky expiry test → use `LOCK_TTL_MS=200` and poll with timeout, never `sleep` fixed.
- Ghost locks after restart → sweeper rebuilds from ZSET; booked set rebuilt from DB.
