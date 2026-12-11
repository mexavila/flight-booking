---
name: setup-environment
description: Use to prepare or repair the dev environment: dependencies, Docker services (Postgres, Redis), database schema and seed data.
---
# Skill: setup-environment

One idempotent command prepares everything that already exists in the repo:
```bash
python scripts/setup.py              # .env, Python venv + pip deps, npm deps, docker postgres+redis, alembic migrate, seed
python scripts/setup.py --only backend|frontend|services|db|env
python scripts/setup.py --no-docker  # no Docker: tests still run
```
`make setup` is the same. Run it at session start and after any change to `requirements.txt`, `package.json`, migrations or compose.

## What the AI may do WITHOUT asking
Create `backend/.venv` · `pip install -r backend/requirements.txt` · `npm install` (repo root, workspaces) · copy `.env.example` → `.env` ·
`docker compose up -d postgres redis` · `alembic upgrade head` · run the seed · start/stop this project's compose services.

## ASK the user first
Global/system installs or `sudo` · adding a dependency not listed in `GUIA.md` (justify it, record in `docs/architecture.md`) ·
`docker compose down -v` or anything that deletes data volumes · changing ports or the fixed stack.

## How the database is created (never improvise)
1. Container `postgres` (docker-compose) creates the database from `POSTGRES_DB/USER/PASSWORD` in `.env`.
2. Schema ONLY via Alembic migrations (`alembic revision --autogenerate`, review, then `alembic upgrade head`).
3. Demo data via `python -m app.infrastructure.seed` (idempotent). Never create tables by hand or with `create_all` outside tests.
4. `docker compose up` alone must yield a working system: api command = migrate → seed → uvicorn (GUIA P1.1).

## Test environment (no Docker needed)
Tests use SQLite in-memory (`aiosqlite`, `create_all` in `tests/backend/conftest.py`) and `fakeredis[lua]` (Lua needs `lupa`).
Optional: `TEST_DATABASE_URL=postgresql+asyncpg://...` to run integration tests against real Postgres.

## Troubleshooting
| Symptom | Fix |
|---|---|
| `alembic` cannot connect | services not up → `python scripts/setup.py --only services`; check `DATABASE_URL` in `.env` |
| Port 5432/6379/8000/5173 in use | stop the other process or ask the user before changing ports |
| `fakeredis` Lua error / `lupa` missing | `pip install "fakeredis[lua]"` inside `backend/.venv` |
| `npm` workspace errors | run `npm install` at the repo ROOT, not inside `frontend/` |
| Wrong Python | need 3.12+, Node 20+; recreate venv: delete `backend/.venv` and re-run setup |
| Docker not installed | continue with tests (SQLite+fakeredis); ask user to install Docker Desktop for manual/load runs |
