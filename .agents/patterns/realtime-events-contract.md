# Contracts: REST + WebSocket events (source of truth — update on every change)

Identity: header `X-Session-Id: <uuid>`. Errors: `{"code": "...", "message": "..."}`.

## REST
| Method & path | Purpose | Success | Errors |
|---|---|---|---|
| `GET /api/flights?origin=&destination=&date=` | Search flights | 200 list | 422 |
| `GET /api/flights/{id}` | Flight detail | 200 | 404 |
| `GET /api/flights/{id}/seats` | Seat map snapshot + `seq` | 200 | 404 |
| `POST /api/flights/{id}/seats/{seat}/lock` | Lock seat (TTL) | 200 `{expires_at}` | 409 `SEAT_LOCKED`/`SEAT_BOOKED`, 422 `MAX_SEATS` |
| `DELETE /api/flights/{id}/seats/{seat}/lock` | Release own lock | 204 | 403 `NOT_OWNER` |
| `POST /api/bookings` | Confirm purchase (mock payment) `{flight_id, seats[], passenger, payment}` | 201 `{code, ticket}` | 410 `LOCK_EXPIRED`, 409, 402 `PAYMENT_DECLINED` |
| `GET /api/bookings/{code}` | Ticket | 200 | 404 |
| `GET /api/flights/{id}/occupancy` | `{available, locked, booked, total}` | 200 | 404 |
| `PATCH /api/admin/flights/{id}/status` | Set `SCHEDULED|DELAYED|CANCELLED|SOLD_OUT` (demo admin) | 200 | 404 |
| `GET /health` | Liveness | 200 | |

## Admin API (Phase 7 — test tool, requires `X-Admin-Token`)
All admin REST calls need header `X-Admin-Token: <ADMIN_TOKEN>`. Errors: `401 ADMIN_UNAUTHORIZED` (missing/wrong token), `404` when `ADMIN_ENABLED=false`. Never linked from the public UI; off in production.

**Seat selector** (body of book/lock/release): `{ "seats": ["12A","12B"] }` **or** `{ "count": 10, "pick": "random"|"first" }` **or** `{ "all": true }`.

| Method & path | Body | Success |
|---|---|---|
| `PATCH /api/admin/flights/{id}/status` | `{status, delay_minutes?}` | 200 flight |
| `POST /api/admin/flights/{id}/seats/book` | selector + `force?` | 200 `{requested, applied:[seat], skipped:[{seat,reason}], booking_code}` |
| `POST /api/admin/flights/{id}/seats/lock` | selector + `ttl_seconds?`, `force?` | 200 `{requested, applied, skipped}` |
| `POST /api/admin/flights/{id}/seats/release` | selector (`all` = every lock of the flight) | 200 `{released:[seat]}` |
| `POST /api/admin/flights/{id}/reset` | — | 200 `{cleared_bookings, cleared_locks}` |
| `POST /api/admin/flights/{id}/simulate` | `{action:"start"\|"stop", mode?, interval_ms?}` | 200 `{running, mode, interval_ms}` |
| `GET /api/admin/simulations` | — | 200 `[{flight_id, mode, interval_ms, started_at}]` |

Skip reasons: `SEAT_BOOKED`, `SEAT_LOCKED_BY_OTHER`, `SEAT_INVALID`, `NO_SEATS_LEFT`. Admin lock owners are synthetic (`admin:<uuid>`), ignore `MAX_SEATS_PER_SESSION`, TTL 5..3600 s. Admin bookings carry `source="admin"`, total 0, normal `FB-XXXXXX` code. Admin ops bypass `FLIGHT_NOT_BOOKABLE`; booked seats are never overridden.

## WebSocket
- `WS /ws/flights` → search list updates (`flight.updated`).
- `WS /ws/flights/{id}` → on connect: `snapshot`; then deltas for that flight.
- Client sends `{"type":"ping"}` every 20s; server replies `pong`. Server closes idle > 60s.

### Envelope
```json
{ "type": "seat.locked", "flight_id": "…", "seq": 128, "ts": "2026-01-01T12:00:00Z", "payload": { } }
```
| `type` | `payload` | Emitted when |
|---|---|---|
| `snapshot` | `{seats:[{seat,state,locked_until?}], occupancy}` | WS connect / resync |
| `seat.locked` | `{seat, locked_until, by_me?}` | Lock OK (`by_me` set per recipient only on client side by comparing session) |
| `seat.released` | `{seat, reason:"manual"\|"expired"}` | Manual release or TTL expiry |
| `seat.booked` | `{seat}` | Booking committed (permanent) |
| `flight.occupancy` | `{available, locked, booked, total}` | After any seat event (coalesce ≤ 250 ms) |
| `flight.updated` | `{id, status, delay_minutes, departure_at}` | Admin status change / delay / auto SOLD_OUT. Effective departure = scheduled + delay (computed by the client). |
| `flight.resync` | `{reason:"reset"\|"bulk"}` | Admin reset/bulk change: client discards deltas and refetches seats + occupancy |

`seat.released.reason` ∈ `manual | expired | forced` (`forced` = admin release). Every admin action emits one event per affected seat with increasing `seq`, so real-time behavior matches the real flows.

States: `AVAILABLE | LOCKED | BOOKED`. The server never sends the lock owner's session id to other clients.

## Client resync rule
If `seq` jumps by more than +1, or on reconnect → discard deltas, refetch `GET …/seats`, continue.

## Shared types
Pydantic models → OpenAPI (`shared/openapi.json`) + `shared/events.schema.json` → `make types` → `shared/api-types.ts`.
