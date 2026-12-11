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
| `flight.updated` | `{id, status, departure?, price?}` | Admin status change / delay |

States: `AVAILABLE | LOCKED | BOOKED`. The server never sends the lock owner's session id to other clients.

## Client resync rule
If `seq` jumps by more than +1, or on reconnect → discard deltas, refetch `GET …/seats`, continue.

## Shared types
Pydantic models → OpenAPI (`shared/openapi.json`) + `shared/events.schema.json` → `make types` → `shared/api-types.ts`.
