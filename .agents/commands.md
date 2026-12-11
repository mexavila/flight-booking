# Commands

All commands run from repo root. Prefer `make` targets.

| Command | What it does |
|---|---|
| `make setup` | `python scripts/setup.py` — .env, venv + deps, npm deps, Docker postgres+redis, migrate + seed (idempotent) |
| `make up` | `docker compose up --build` (postgres, redis, api, web) |
| `make down` | Stop and remove containers |
| `make dev-api` | Run FastAPI with reload (`uvicorn app.main:app --reload`) |
| `make dev-web` | Run Vite dev server |
| `make migrate` | `alembic upgrade head` |
| `make seed` | Load demo flights, aircraft seat layouts |
| `make test` | `python tests/run_all.py` — all tests in `/tests` + lint + build (the gate) |
| `make test-api` / `make test-web` | One side only (`run_all.py --only api|web`) |
| `make lint` | `ruff check` + `mypy` / `eslint` + `tsc --noEmit` |
| `make build` | Frontend production build + backend import check |
| `make types` | Regenerate `shared/` TS types from OpenAPI and event schema |
| `make check` | Alias of `make test` — **must be ALL GREEN before every commit or phase change** |
| `make load` | Load smoke test (locust, `tests/backend/load`) |

## Git
```bash
git switch -c feature/<short-name>          # BEFORE any change
git add -A && make check && git commit -m "feat(seats): add redis seat lock"
```
Conventional Commits: `feat|fix|refactor|test|docs|chore(scope): message`.

## Reusable agent prompts (slash-command style)
Claude Code slash commands live in `.claude/commands/`; other tools: paste from `.agents/prompts.md`.
- `/auto` → "Fully autonomous: all remaining phases and steps until the final checklist; same stop conditions. Full text in `.agents/prompts.md` §6."
- `/phase` → "Autonomously execute all remaining steps of the current phase of GUIA.md with the run-tests gate after each step; stop only on 3 failed fix attempts or decisions outside GUIA §3."
- `/continue` → "Follow GUIA.md §0: read AGENTS.md + GUIA.md, verify git state and run `python tests/run_all.py`, reconcile the pointer, then analyze (analyze-first) the next unfinished step and wait for approval."
- `/analyze <task>` → "Follow AGENTS.md §4 steps 1-3. Read-only. Output: affected files, plan, tests, risks, questions. Wait for approval."
- `/implement` → "Execute the approved plan. Branch → tests first (in /tests) → code → run-tests skill until ALL GREEN → commit. Summarize in ≤10 lines."
- `/test` → "Follow skills/run-tests: `python tests/run_all.py`; on failure diagnose, fix, re-run everything; do not advance until ALL GREEN."
- `/review` → "Review the diff against SOLID, DoD (AGENTS.md §8), design tokens, concurrency safety. Output findings by severity."
- `/docs` → "Run skills/docs-deliverables. Update README, architecture.md, ia.md from the current code and ai-log."
- `/scale` → "Update docs/scaling.md with current bottlenecks and next steps beyond 1000 users."
