# Improvement 001 — Admin panel for real-time testing (PHASE 7)

> Self-contained spec. The AI must (1) paste the **PHASE 7** block below into `GUIA.md` (after Phase 6, before the final checklist),
> (2) merge **Contract additions** into `.agents/patterns/realtime-events-contract.md`, (3) log the deviation in `GUIA.md §13`,
> (4) execute P7.0 → P7.11 on branch `feature/admin-panel` following AGENTS.md (analyze-first, tests in `/tests`, run-tests gate).
> The system already exists: **read the current code first and adapt names/paths; do not rewrite what works.** Reuse existing use cases, ports and components.

## Goal
A `/admin` area to **test real time without waiting for real users**:
1. Change a flight's status (SCHEDULED, DELAYED, CANCELLED, SOLD_OUT) → the public flight list (`/`) updates **without reloading** (US1 rule).
2. Fill seats live: book (occupy), lock (simulate other users), release, fill N random / all, reset the flight, and run a demand simulation.
3. See the effect instantly in: search list, seat map, occupancy dashboard, and an admin **event log**.

## Decisions (do NOT re-decide)
| Topic | Decision |
|---|---|
| Auth (deviation from "no auth") | Admin endpoints only: header `X-Admin-Token` == env `ADMIN_TOKEN` (constant-time compare, `hmac.compare_digest`). `ADMIN_ENABLED=false` → admin routes return 404. `.env.example`: `ADMIN_ENABLED=true`, `ADMIN_TOKEN=admin-dev-token`. Public WS stay read-only and tokenless. Add header to CORS allow-list. Document as a test tool, off in production. |
| Reuse | Admin use cases call the SAME ports/adapters as user flows (`SeatLockStore`, `BookingRepository`, `EventPublisher`, `Clock`). No duplicated business rules; DB `UNIQUE(flight_id, seat_number)` still the last defense. |
| Admin identity | Synthetic lock owner `admin:<uuid>`; ignores `MAX_SEATS_PER_SESSION`. Admin lock TTL default `LOCK_TTL_SECONDS`, optional `ttl_seconds` 5..3600 (never permanent; sweeper handles expiry as usual). |
| Admin bookings | One booking per call: `source="admin"` (new column, default `"web"`), passenger `Reserva de prueba (admin)`, total 0, normal `FB-XXXXXX` code. |
| Conflicts | Admin book/lock on a seat locked by a real user or already booked → seat is **skipped** with reason, unless `force=true` (steals the user's lock; that user later gets 409/410 on confirm). Booked seats are never overridden. Partial success is OK. |
| Flight status rules | Admin ops bypass `FLIGHT_NOT_BOOKABLE`. `delay_minutes` (int ≥1) required when `DELAYED`, forced to 0 otherwise (new column if missing). Auto: booking makes booked==total → `SOLD_OUT` (emit `flight.updated`); `reset` on a `SOLD_OUT` flight → `SCHEDULED`. Manual `SOLD_OUT` with free seats is allowed (test case). |
| Reset | `POST …/reset`: deletes bookings/booking_seats of that flight, clears Redis locks + booked set, then emits `flight.resync` + `flight.occupancy`. Destructive: UI confirm modal. Unbooking single seats is OUT of scope. |
| Simulation | In-memory background task per flight (single instance; documented limit). Modes `book` | `lock` | `mixed` (lock, then ~50% get booked before expiry, rest expire). `interval_ms` 200..10000 (default 1000). Auto-stop at sold out, on stop call and on app shutdown. One per flight. |

## Contract additions (merge into the contract doc)
All admin REST calls need `X-Admin-Token`. Errors: `401 ADMIN_UNAUTHORIZED`, `404` when disabled.
Selector (body for book/lock/release): `{ "seats": ["12A","12B"] }` **or** `{ "count": 10, "pick": "random"|"first" }` **or** `{ "all": true }`.

| Method & path | Body | Success |
|---|---|---|
| `PATCH /api/admin/flights/{id}/status` | `{status, delay_minutes?}` | 200 flight |
| `POST /api/admin/flights/{id}/seats/book` | selector + `force?` | 200 `{requested, applied:[seat], skipped:[{seat,reason}], booking_code}` |
| `POST /api/admin/flights/{id}/seats/lock` | selector + `ttl_seconds?`, `force?` | 200 `{requested, applied, skipped}` |
| `POST /api/admin/flights/{id}/seats/release` | selector (`all` = every lock of the flight) | 200 `{released:[seat]}` |
| `POST /api/admin/flights/{id}/reset` | — | 200 `{cleared_bookings, cleared_locks}` |
| `POST /api/admin/flights/{id}/simulate` | `{action:"start"\|"stop", mode?, interval_ms?}` | 200 `{running, mode, interval_ms}` |
| `GET /api/admin/simulations` | — | 200 `[{flight_id, mode, interval_ms, started_at}]` |

Skip reasons: `SEAT_BOOKED`, `SEAT_LOCKED_BY_OTHER`, `SEAT_INVALID`, `NO_SEATS_LEFT`.
Events: reuse `seat.locked`, `seat.released`, `seat.booked`, `flight.occupancy`, `flight.updated`. New/extended:
- `flight.updated` payload now `{id, status, delay_minutes, departure_at}` (effective time = scheduled + delay is computed by the client).
- `seat.released.reason` adds `"forced"` (admin release) .
- **`flight.resync`** `{reason:"reset"|"bulk"}` on `flight:{id}` channel: clients discard deltas and refetch `GET …/seats` + occupancy.
Every admin action emits one event per affected seat (with increasing `seq`) so real-time behavior equals the real flows; `flight.occupancy` stays coalesced.

---
## PHASE 7 — Admin panel · branch `feature/admin-panel`  (paste into GUIA.md)
- [ ] **P7.0 Prepare** — all green baseline; read current code; paste this phase into GUIA.md, merge contract additions, log §13 deviation ("admin token auth, requested by user"); set pointer. Write findings (existing names/paths) in §14.
- [ ] **P7.1 Admin guard & config** — settings `ADMIN_ENABLED`, `ADMIN_TOKEN`; `require_admin` dependency; CORS header; `.env.example`. Tests: no token → 401, wrong → 401, ok → 200, disabled → 404, constant-time compare used.
- [ ] **P7.2 Flight status (delay + auto SOLD_OUT)** — migration `delay_minutes` (if missing); extend `PATCH …/status`; auto SOLD_OUT/back rules; emit `flight.updated` to `flights` + `flight:{id}`. Tests: validation (DELAYED needs minutes), each status, WS client on `/ws/flights` receives the event.
- [ ] **P7.3 Admin use cases** — `application/admin/`: `AdminBookSeats`, `AdminLockSeats`, `AdminReleaseSeats`, `AdminResetFlight`, `SeatSelectorResolver` (random/first/all among AVAILABLE); migration `bookings.source`. Race-safe: on `IntegrityError` fall back to per-seat inserts and skip duplicates. Tests (fake ports): applied/skipped, force, selector modes, booked never overridden, sold-out auto, reset.
- [ ] **P7.4 Admin REST** — `api/admin.py` per contract, DTOs, error mapping. Tests: each endpoint + WS events observed by a second client with increasing `seq`.
- [ ] **P7.5 Resync & forced release** — `flight.resync` event, `reason:"forced"`; regenerate shared types (`make types`); frontend hooks handle both. Tests: backend emits; hook refetches on resync.
- [ ] **P7.6 Demand simulation** — service + start/stop/list endpoints + lifespan cleanup; modes book/lock/mixed; stops at sold out. Tests with tiny interval (poll, no sleeps): events flow, stop works, one per flight, shutdown cancels.
- [ ] **P7.7 Admin shell (frontend)** — routes `/admin` and `/admin/flights/:id`; token gate (`sessionStorage`, never localStorage; clear button); `lib/adminApi.ts` adds `X-Admin-Token`; handle 401/404 with clear Spanish messages; no link from public nav. Tests: gate, 401 flow.
- [ ] **P7.8 Admin flights panel** — table of ALL flights (live via `useFlightsLive`), status select + delay minutes input, instant optimistic-free update (server event is the source), link "Gestionar asientos". Tests: change status calls PATCH; row updates on `flight.updated` without reload.
- [ ] **P7.9 Admin seat manager** — reuse `SeatMap` with `mode="admin"` (multi-select), action bar: Reservar · Bloquear · Liberar; quick actions: "Llenar 10 aleatorios", "Llenar todo", "Bloquear 10", "Liberar bloqueos", "Reiniciar vuelo" (confirm modal); simulation controls (mode, interval, start/stop); live occupancy strip (reuse dashboard `Stat`); **event log** (last 50 WS events: time, type, seat, seq). Design tokens only; accessible. Tests: actions call the right endpoints; log shows incoming events; reset requires confirmation.
- [ ] **P7.10 Real-time regression (user-facing)** — tests that prove, with NO reload: public list shows CANCELLED/DELAYED(+min)/SOLD_OUT badge after admin change; seat map in another client reflects admin book/lock/release/reset; dashboard counters follow. Backend two-client WS tests per action.
- [ ] **P7.11 Docs & gate** — README section "Panel de administración (pruebas)" with the 2-tab test script (tab A `/`, tab B `/admin`); architecture.md (admin module, token, test-only, how to disable); ia.md/ai-log; scaling.md note (simulation is per-instance; use a Redis flag + leader to scale). Full gate ALL GREEN → merge.

## Manual test script (for README)
1. Tab A: open `/`, search a route. Tab B: open `/admin`, enter token.
2. B: set a flight to CANCELLED → A shows the badge instantly. DELAYED 45 → A shows "+45 min". Back to SCHEDULED.
3. Tab C: open `/flights/<id>`. B: "Llenar 10 aleatorios" → C greys seats live; "Bloquear 10" → amber seats that expire on their own.
4. B: "Llenar todo" → flight becomes SOLD_OUT in A. "Reiniciar vuelo" → everything frees, status returns to SCHEDULED.
5. B: start simulation `mixed` 500 ms → watch the dashboard and the event log move.
