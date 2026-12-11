---
name: backend-fastapi
description: Use when creating or changing backend code (endpoints, services, repositories, migrations, WebSocket handlers) in FastAPI.
---
# Skill: backend-fastapi

## Layout (default FastAPI + hexagonal-lite)
```
backend/app/
├── main.py                      # app factory, routers, lifespan (start sweeper)
├── config.py                    # pydantic-settings (LOCK_TTL_SECONDS=420, ...)
├── domain/                      # entities, value objects, errors, ports (Protocols). NO framework imports
├── application/                 # use cases/services: SearchFlights, LockSeat, ReleaseSeat, ConfirmBooking, GetOccupancy
├── infrastructure/              # SQLAlchemy repos, Redis lock store, Redis pub/sub broker, seed
├── api/                         # routers (REST), ws.py (WebSockets), schemas (Pydantic DTOs), deps.py
```
Tests for this code live in `/tests/backend/{unit,integration,concurrency}` (NOT inside `backend/`).
Dependency rule: `api → application → domain ← infrastructure`. Domain never imports outside itself.

## Steps for a new use case
1. Define/extend port(s) in `domain/ports.py` (e.g. `SeatLockStore`, `EventPublisher`, `BookingRepository`).
2. Write the use case in `application/` receiving ports via constructor (DIP).
3. Implement adapters in `infrastructure/`.
4. Expose via router; inject through `Depends` in `api/deps.py`. Routers hold NO business logic.
5. DTOs in `api/schemas.py` (Pydantic v2). Never return ORM models.
6. Tests in `/tests/backend`: unit (fake ports) → integration (httpx `AsyncClient`, fakeredis, test db).
7. Run skill `run-tests` until ALL GREEN; run `make types` if DTOs changed.

## Conventions
- `async` everywhere; type hints required; `ruff` + `mypy --strict` on `app/`.
- Domain errors → HTTP via a single exception handler: `SeatAlreadyLocked→409`, `SeatBooked→409`, `LockExpired→410`, `NotFound→404`, `Validation→422`.
- Error body: `{"code": "SEAT_LOCKED", "message": "..."}` (stable `code`, Spanish `message`).
- Session identity: `X-Session-Id` header (UUID from client). No auth.
- Logging: structured, one line per lock/release/booking with `flight_id`, `seat`, `session_id`.
- Migrations: Alembic only; never `create_all` outside tests.

## Troubleshooting
- Event loop errors in tests → ensure `pytest-asyncio` mode `auto`.
- Alembic mismatch → `alembic current`, `alembic upgrade head`.
- CORS errors → allow the Vite origin in `config.py`.
