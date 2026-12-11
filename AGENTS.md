# AGENTS.md — Real-Time Flight Booking System

> Entry point for ANY AI agent (Claude, Copilot, Cursor, Cline, Codex...). Read this first, fully.
> Code, comments, commits and agent files: **English**. User-facing docs (README, docs/*.md) and UI text: **Spanish**.

## 0. SESSION START (every new session, before anything else)
1. Read this file, then **`GUIA.md`** (step-by-step plan + progress tracker).
2. Follow `GUIA.md §0 Resume protocol`: find the CURRENT POINTER, verify with git + `python tests/run_all.py`, continue with the first unfinished step.
3. Update `GUIA.md` (checkbox, pointer, session log) after every completed step. Never leave it stale.

## 1. Project
Prototype for an airline: search flights, live seat map, temporary seat lock (7 min), mock payment
confirmation, and live occupancy dashboard. Core challenge: **no double booking** + **instant sync
across clients** (WebSockets). Target: **1000 concurrent users** (see `docs/scaling.md` for beyond).

## 2. Fixed stack (do NOT change without asking)
| Layer | Choice |
|---|---|
| Backend | **FastAPI** (Python 3.12), Pydantic v2, SQLAlchemy 2 (async) + Alembic |
| DB / state | **PostgreSQL** (source of truth) + **Redis** (locks, pub/sub, cache) |
| Realtime | FastAPI native **WebSockets**, Redis pub/sub for fan-out |
| Frontend | **React 18 + TypeScript + Vite**, Tailwind CSS, TanStack Query, React Router |
| Tests | All in `/tests`: `pytest` + `pytest-asyncio` + `httpx` + `fakeredis`; `vitest` + React Testing Library |
| Infra | `docker-compose` (api, web, postgres, redis) |

## 3. IMPORTANT — hard rules (never skip)
1. **Before any change**, create and checkout a branch `feature/<short-name>`. Make and commit changes there.
2. **Write automated tests for ALL code** you add or modify. Tests live ONLY in `/tests` (never inside `backend/` or `frontend/`).
3. **Compile/build and pass ALL tests before committing**: run `python tests/run_all.py` (or `make check`). Never commit red.
4. **Test gate:** if any test fails, diagnose, fix the root cause and re-run everything. You may NOT advance (commit, next task, next phase) until all tests pass. Follow `.agents/skills/run-tests/SKILL.md`.
5. **Analyze first, implement after** (see §4).
6. Follow **SOLID** and the architecture in `.agents/patterns/architecture-solid.md`.
7. Use ONLY the design tokens in `.agents/design/design-system.md`. No ad-hoc colors, fonts or spacing.
8. Never guess: look it up (see `.agents/triggers.md`).
9. You MAY install the project's declared dependencies and start its Docker services yourself (`python scripts/setup.py`, skill `setup-environment`). ASK before global/system installs, new dependencies, or deleting data.

## 4. Workflow: Analyze → Plan → Confirm → Implement → Verify
1. **Analyze** (read-only): read the relevant files, list affected modules, risks, and open questions.
2. **Plan**: output a short plan (files to touch, tests to write, events/contracts impacted). Use skill `analyze-first`.
3. **Confirm**: STOP and wait for user approval, unless the user already said "implement/go ahead".
4. **Implement** on a `feature/*` branch, test-first when possible.
5. **Verify**: `python tests/run_all.py` until ALL GREEN (skill `run-tests`), then commit (Conventional Commits). Report what changed + how it was verified.

## 5. Repo map (default structures, minimal files)
```
/
├── AGENTS.md  GUIA.md  CLAUDE.md  Makefile  scripts/setup.py  docker-compose.yml  README.md
├── .agents/            # triggers, skills, patterns, design, commands, plan, ai-log
├── backend/            # FastAPI: app/{domain,application,infrastructure,api}
├── frontend/           # Vite React: src/{features,components,lib,styles}
├── tests/              # ALL tests: backend/ (pytest), frontend/ (vitest), run_all.py, reports/
├── shared/             # generated TS types (OpenAPI) + events.schema.json
└── docs/               # ia.md, architecture.md, scaling.md (mandatory deliverables)
```

## 6. Where to find what
| Need | Read |
|---|---|
| When/what to check before acting | `.agents/triggers.md` |
| Commands (make, git, tests) | `.agents/commands.md` |
| Architecture + SOLID layering | `.agents/patterns/architecture-solid.md` |
| WS events, REST contract | `.agents/patterns/realtime-events-contract.md` |
| Colors, typography, components | `.agents/design/design-system.md` |
| Environment, deps, DB, Docker | `.agents/skills/setup-environment/SKILL.md` (`python scripts/setup.py`) |
| Prompts to give the AI | `.agents/prompts.md` |
| Run tests / fix failures loop | `.agents/skills/run-tests/SKILL.md`, `tests/README.md` |
| **Where are we / what is next / step specs** | **`GUIA.md`** |
| Skills (step-by-step procedures) | `.agents/skills/*/SKILL.md` |
| Log AI usage (feeds docs/ia.md) | `.agents/ai-log.md` |

## 7. Token economy
- Use framework defaults (FastAPI, Vite, Tailwind, TanStack Query). No custom scaffolding or extra abstractions.
- Read only files relevant to the task; prefer `grep`/directory listing over opening everything.
- Do not re-print unchanged files; show diffs or file paths. Keep replies short; no restating the prompt.
- One file = one responsibility; small files are cheaper to load.

## 8. Definition of Done
- [ ] On `feature/*` branch; Conventional Commit message
- [ ] Tests written in `/tests`; last full `python tests/run_all.py` is ALL GREEN (lint, api, web, build)
- [ ] No double booking possible (concurrency test exists if seat logic touched)
- [ ] Events/DTOs updated in contract doc + `shared/` types regenerated (`make types`)
- [ ] UI uses design tokens only; accessible (labels, focus, non-color cues)
- [ ] `GUIA.md` updated (checkbox, pointer §1, session log §14)
- [ ] Docs updated if behavior/architecture changed; entry added to `.agents/ai-log.md`

## 9. Do NOT
- Add auth, payments providers, or microservices (out of scope; payment is mocked).
- Store seat truth only in memory. DB constraint is the last line of defense.
- Add dependencies without justification in `docs/architecture.md`.
