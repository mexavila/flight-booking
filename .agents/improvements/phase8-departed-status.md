# Improvement 002 — Status "Ya salió" (DEPARTED): automatic, GMT-5 Bogotá (PHASE 8)

> Self-contained spec. The AI must (1) paste the **PHASE 8** block into `GUIA.md` after the last phase (before the final checklist),
> (2) merge **Contract additions** into `.agents/patterns/realtime-events-contract.md` and the status row into `.agents/design/design-system.md`,
> (3) log the change in `GUIA.md §13` ("new status requested by user"), (4) execute P8.0 → P8.9 on branch `feature/departed-status`
> following AGENTS.md (analyze-first, tests in `/tests`, run-tests gate, commit per step).
> The system already exists: **read the current code first and adapt names/paths; reuse existing use cases, ports and components.**
> Parts that depend on other improvements are marked *(if present)*; if absent, skip them and note it in `GUIA.md §14`.

## Goal
Once a flight's departure time has passed (Bogotá time, UTC-5), the flight:
1. **changes status by itself** to `DEPARTED` ("Ya salió"), live, with no page reload;
2. **cannot be booked anymore**: no seat locks, no checkout, enforced by the server even if the UI is stale.

## Decisions (do NOT re-decide)
| Topic | Decision |
|---|---|
| Business timezone | `America/Bogota` (UTC-5, no DST), env `APP_TIMEZONE`. Store ALL instants as **UTC timezone-aware** (never naive). API returns ISO-8601 with offset. Frontend formats with `timeZone: "America/Bogota"` explicitly (never browser-local) via one shared `formatBogota` util. Add `tzdata` to `requirements.txt` (needed on Windows). |
| "Today" and day filters | Default search date = today **in Bogotá** (not UTC, not browser: at 20:00 Bogotá it is already tomorrow in UTC). The `date` filter = `[00:00, 24:00)` Bogotá converted to UTC. Seed data is generated in Bogotá time. |
| New status | `DEPARTED` — label "Ya salió". Statuses: `SCHEDULED, DELAYED, CANCELLED, SOLD_OUT, DEPARTED`. |
| Departed rule | `effective_departure = departure_at + delay_minutes` (0 if the column does not exist). `is_departed(now) = status == DEPARTED or (status != CANCELLED and now >= effective_departure)`. At the exact departure instant → departed. No booking cutoff before departure (future option `BOOKING_CLOSE_MINUTES`, out of scope). |
| Transitions | Automatic: `SCHEDULED/DELAYED/SOLD_OUT → DEPARTED`. `CANCELLED` never becomes DEPARTED. `DEPARTED` is terminal (no status change back; only admin *reschedule*, P8.8). A delay can postpone departure only while it is still in the future; otherwise `409 FLIGHT_DEPARTED`. |
| Two enforcement layers | (1) **Guard** in every write path (`LockSeat`, `ConfirmBooking` even with a valid lock, admin seat ops): time is the source of truth. (2) **`FlightDepartureScheduler`** (lifespan task, every `DEPARTURE_CHECK_INTERVAL_MS`=5000) flips status and emits events. If the guard finds a departed flight not yet flipped (scheduler lag/restart) it triggers the same idempotent transition. Run one scheduler pass at startup (catch-up). |
| Multi-instance safe | Compare-and-set in DB: `UPDATE flights SET status='DEPARTED' WHERE id=:id AND status IN ('SCHEDULED','DELAYED','SOLD_OUT')`; only the caller with `rowcount == 1` cleans up and publishes. Scheduler candidates query: `status IN (…) AND departure_at <= now` (index on `departure_at`), then filter with the delay in Python. |
| Cleanup on departure | Remove every Redis lock of the flight (keys + ZSET), stop any admin simulation of it *(if present)*, publish `flight.updated`, `flight.resync {reason:"departed"}`, `flight.occupancy`. Booked seats, bookings and tickets stay untouched/viewable. |
| UX | Search list keeps departed flights: badge "Ya salió" (neutral + plane icon), CTA disabled "No disponible". Seat map: read-only banner "Este vuelo ya salió. No es posible reservar." and all seats disabled (dashboard still works). Checkout receiving `FLIGHT_DEPARTED` → message + button back to search. |
| Errors | `409 FLIGHT_DEPARTED` on lock and on `POST /api/bookings` (and admin seat ops). `DELETE …/lock` on a departed flight → `204` no-op. |

## Contract additions (merge into the contract doc)
- Status enum adds `DEPARTED` everywhere (REST DTOs, `flight.updated.status`, `shared/` types via `make types`).
- `flight.updated` shape unchanged: `{id, status, delay_minutes?, departure_at}`; here `status:"DEPARTED"`.
- `flight.resync.reason` adds `"departed"` (define the event if missing: clients discard deltas and refetch `GET …/seats` + occupancy).
- Error table: `FLIGHT_DEPARTED 409`. Config: `APP_TIMEZONE=America/Bogota`, `DEPARTURE_CHECK_INTERVAL_MS=5000` (in `.env.example`).
- Design system status table: `DEPARTED` → Badge **neutral** (`--color-text-muted` on `--color-border`), plane icon, text "Ya salió"; seat map banner uses the same neutral tokens.

---
## PHASE 8 — Departed status · branch `feature/departed-status`  (paste into GUIA.md)
- [ ] **P8.0 Prepare** — green baseline; read current code (status enum, Clock port, delay column, `flight.resync`, admin phase present?); paste this phase into GUIA.md, merge contract + design additions, set pointer, write findings in §14.
- [ ] **P8.1 Time foundation (Bogotá)** — `domain/time.py` (`BOGOTA`, `bogota_today(now)`, `bogota_day_range(date) -> (start_utc, end_utc)`, `to_bogota`); `Clock.now()` returns aware UTC (settable fake clock for tests); `UTCDateTime` SQLAlchemy type decorator (re-attach UTC on SQLite); `APP_TIMEZONE`, `tzdata`; fix search date filter and seed to Bogotá. Tests: day range edge cases (23:30 Bogotá = 04:30 UTC next day), today at 20:00 Bogotá, fake clock, aware round-trip on SQLite.
- [ ] **P8.2 Domain + migration** — `FlightStatus.DEPARTED`, `Flight.effective_departure`, `Flight.is_departed(now)`, precedence rules; migration (if Postgres enum: `ALTER TYPE … ADD VALUE`) + index on `departure_at`. Tests: boundary equality, delay postpones, CANCELLED precedence, SOLD_OUT passes to departed.
- [ ] **P8.3 Booking guard** — `EnsureFlightBookable` domain service used by `LockSeat`, `ConfirmBooking` and admin seat ops *(if present)*; error `FLIGHT_DEPARTED 409`; lazy idempotent transition when the guard detects an unflipped departed flight. Tests per path: lock, confirm with valid lock after departure, exact boundary, delayed flight still bookable until effective time, release is no-op.
- [ ] **P8.4 Transition + scheduler** — `MarkFlightDeparted` use case (repo `mark_departed_if_active` compare-and-set, lock cleanup, simulation stop, events `flight.updated` + `flight.resync{departed}` + `flight.occupancy`); `FlightDepartureScheduler` in lifespan with startup catch-up and `DEPARTURE_CHECK_INTERVAL_MS`. Tests with fake clock (poll, no sleeps): flips once and emits events, locks cleared, two schedulers in parallel → exactly one publish, restart catch-up, CANCELLED untouched, delay respected.
- [ ] **P8.5 Seed & demo data** — seed includes: flights earlier today (already departed), flights later today and next days, and **two demo flights `DEMO-SOON` departing ~2 and ~5 minutes after seeding** (recreated on every `make seed`). Tests: seed idempotent and produces the three cases.
- [ ] **P8.6 API & types** — DTOs/validation with `DEPARTED`, `FLIGHT_DEPARTED` mapping, OpenAPI/`make types` regenerated, `.env.example`. Tests: REST errors; WS client on `/ws/flights` receives `flight.updated` DEPARTED and a client on `/ws/flights/{id}` receives `flight.resync`.
- [ ] **P8.7 Frontend** — `formatBogota` util used in list, seat map header, checkout and ticket; default search date = today in Bogotá; badge "Ya salió"; disabled CTA; read-only seat map + banner; checkout `FLIGHT_DEPARTED` flow; list updates live from `flight.updated` with no reload; handle `flight.resync{departed}`. Tests: badge/CTA, banner and disabled seats, live list update, checkout error, date util edge cases.
- [ ] **P8.8 Admin support** *(only if the admin panel exists)* — manual status `DEPARTED` allowed (terminal); PATCH to any other status on a departed flight → `409 FLIGHT_DEPARTED`; new `POST /api/admin/flights/{id}/reschedule {minutes_from_now:1..1440}` (departure = now + N, delay 0, status SCHEDULED, emits `flight.updated`; allowed also on DEPARTED flights so tests can be repeated) and admin buttons "Salir en 1 / 2 / 5 min". Tests: rules + event. If the admin panel is absent: note in §14.
- [ ] **P8.9 Regression, docs, gate** — end-to-end tests (two WS clients: lock held by A, flight departs → A's lock disappears, B's list flips, A's confirm → 409). README section "Estado 'Ya salió'" with the manual script below; architecture.md (time as source of truth, two layers, compare-and-set); ia.md/ai-log; scaling.md note (scheduler per instance is safe thanks to CAS; at scale replace polling with a Redis ZSET of departures). Full gate ALL GREEN → merge.

## Manual test script (for README)
1. `make seed` → two `DEMO-SOON` flights depart in ~2 and ~5 min (Bogotá time).
2. Tab A: search BOG→MDE for today. Tab B: open the seat map of a `DEMO-SOON` flight and lock a seat.
3. Wait for the time to pass: **A** flips the badge to "Ya salió" and disables "Elegir asiento" without reload; **B** shows the banner, seats disabled, its lock gone; trying to pay returns "Este vuelo ya salió".
4. Flights earlier today are already "Ya salió" from the start. A CANCELLED flight stays "Cancelado".
5. *(admin)* Use "Salir en 1 min" to repeat the test on any flight.
