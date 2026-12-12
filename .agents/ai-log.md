# AI usage log (feeds docs/ia.md) — append an entry for every notable AI contribution

Format:
```
## YYYY-MM-DD — <branch> — <task>
- Tool/model: <name + version>
- Prompt (key): "<short prompt>"
- Output used: <what was accepted>
- Problem found & my fix: <wrong/suboptimal AI output and how it was corrected>   # "criterio propio"
- Time saved (est.): <min>
```

## Entries

## 2026-12-11 — feature/project-setup → feature/load-and-hardening — full prototype build
- Tool/model: Codex (GPT-5-class CLI agent), autonomous mode
- Prompt (key): "Modo AUTÓNOMO TOTAL… ejecuta todos los pasos pendientes de todas las fases de GUIA.md en orden, tests primero, gate verde, merge por fase"
- Output used: Phases 0–4 accepted end to end (backend hexagonal, Redis Lua locks, WS fan-out, booking flow, dashboard)
- Problem found & my fix: see per-phase entries below (each was diagnosed from the failing test/log and fixed at the root, never by weakening a test)
- Time saved (est.): ~30 h of manual scaffolding, tests and wiring

## 2026-12-11 — feature/project-setup — P0.2/P0.3 test wiring
- Problem: `npm install` split packages between root and `frontend/node_modules`; `jsdom` nested, eslint `.bin` missing, Unicode crash printing to cp1252 console.
- Fix: root devDependency for jsdom, explicit `--no-eslintrc -c .eslintrc.cjs --resolve-plugins-relative-to .`, and `reconfigure(encoding="utf-8")` in `tests/run_all.py`.
- Time saved (est.): 30 min

## 2026-12-11 — feature/flights-search — P1.3 WebSocket tests hung
- Problem: a publish from a test thread to fakeredis deadlocked; hub construction raced the publish.
- Fix: injectable pubsub factory (port), set `app.state.ws_manager` after TestClient starts the lifespan, poll-until-subscribed helper.
- Time saved (est.): 45 min

## 2026-12-11 — feature/seat-map-locking — P2.7 seat map did not re-render on WS deltas
- Problem: SeatMap rendered from a `data` prop while the WS hook patched the query cache → stale UI.
- Fix: SeatMap reads from the TanStack Query cache (`useSeatMap`) so cache patches re-render.
- Time saved (est.): 20 min

## 2026-12-11 — feature/booking-confirmation — P3.5 expiry race flake
- Problem: `ttl_ms=20` expired before the `assert_owned` await; test flaked.
- Fix: poll the Redis key until gone (no fixed sleep) before asserting `LockExpired`.
- Time saved (est.): 15 min

## 2026-12-11 — feature/occupancy-dashboard — P4.2 coalescing test on fakeredis
- Problem: `get_message()` on a fresh fakeredis pubsub returned nothing; burst loop also re-locked a seat.
- Fix: background `listen()` collector, distinct seats per burst, assert ≤5 messages + correct final state.
- Time saved (est.): 30 min

## 2026-12-11 — feature/load-and-hardening — P5.3 load test findings
- Problem: 1000-user run showed `QueuePool limit … overflow` — Postgres `max_connections` (100) exhausted by 4 workers × pool.
- Fix: `max_connections=400`, 8 uvicorn workers, pool 20+10, realistic think time; failures dropped from 43% to 0.3%.
- Time saved (est.): 1 h of tuning

## 2026-12-11 — feature/seed-2027 — schedule extended to Feb 2027
- Prompt (key): "Crea mas vuelos hasta febrero de 2027"
- Problem found & my fix: (1) `seed_flights` compared aware vs naive datetimes (SQLite returns naive), so an incremental seed re-inserted duplicates → normalised keys with `_naive_utc`; (2) `test_lock_max_seats_is_422` assumed a 30×ABCDEF layout and broke when the flight list changed → it now derives the 5 seats from the flight's real `seat_cols`; (3) revenue-independent: kept the seed idempotent by injecting `now` instead of relying on the wall clock.
- Time saved (est.): 25 min

## 2026-12-12 — feature/admin-panel — P7.11 docs and gate
- Tool/model: Copilot SDK in VS Code (model/version not exposed in this session)
- Prompt (key): "Completa la documentación del panel admin de pruebas en base al código existente y ejecuta el gate completo."
- Output used: README, architecture, AI usage and scaling docs updated to reflect the existing Phase 7 implementation; no product code changed.
- Problem found & my fix: README and architecture still described the project as having no authentication and the README's admin request omitted the token/delay; corrected these mismatches and documented the per-process simulation limit.
- Time saved (est.): 20 min

## 2026-12-12 — feature/departed-status — P8.9 departure regression and delivery docs
- Tool/model: Copilot SDK in VS Code (model/version not exposed in this session)
- Prompt (key): "Implementa P8.0 a P8.9 en feature/departed-status y luego haz merge a main y despliega en Docker."
- Output used: Added a two-client regression for departure lock cleanup, realtime status/resync events and the `FLIGHT_DEPARTED` confirmation response; documented the manual demo, time authority, compare-and-set and scheduler scaling.
- Problem found & my fix: The initial regression consumed the seat-map snapshot twice and waited indefinitely; stored and inspected the single initial snapshot, then reran the focused test successfully.
- Time saved (est.): 30 min

## 2026-12-12 — feature/cancelled-flight-ui — Cancelled seat-map lockout
- Tool/model: Copilot SDK in VS Code (model/version not exposed in this session)
- Prompt (key): "Arreglar este caso, estoy eligiendo un asiento en un vuelo, en la administracion cancelo el vuelo. Debe salir un mensaje al usuario de que el vuelo fue cancelado y un boton de volver a ver vuelos que lo lleva al home y no dejarle hacer nada mas. Ahora me deja seguir normal."
- Output used: Added a live cancellation regression and a terminal cancelled-flight view with a return-to-search action; documented the admin-to-seat-map test.
- Problem found & my fix: The seat-map WebSocket ignored `flight.updated`, while the page only had a terminal state for `DEPARTED`; invalidate the flight detail on cancellation and hide all booking controls.

## 2026-12-12 — feature/checkout-validation — P9.5 docs, accessibility, and regression gate
- Tool/model: Copilot SDK in VS Code (model/version not exposed in this session)
- Prompt (key): "Nueva mejora: validación y máscaras en el formulario de pago."
- Output used: Documented the Spanish checkout validation flow and manual cases; added keyboard tab-order and `SEAT_BOOKED` 409 regression coverage alongside 410/402/success.
- Problem found & my fix: The canonical `payment.card_number` request change exposed a departure regression fixture still sending `payment.number`; updated the fixture without changing its 409 assertion.
- Verification: Full lint, API, frontend, and build gate passed (335 API tests, 121 frontend tests).
- Time saved (est.): 25 min
