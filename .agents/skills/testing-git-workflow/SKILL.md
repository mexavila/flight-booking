---
name: testing-git-workflow
description: Use whenever you write tests, create branches, or commit. Enforces branch → tests → green build → commit.
---
# Skill: testing-git-workflow

## IMPORTANT
1. Before ANY change: `git switch -c feature/<short-name>` (kebab-case, ≤4 words). Work and commit only there.
2. Write automated tests for ALL code (new or modified).
3. Compile/build and pass ALL tests before committing: `python tests/run_all.py` (skill `run-tests`; do not advance while red).

## Loop
1. Branch. 2. Write failing test. 3. Implement minimal code. 4. `python tests/run_all.py --only api|web` for fast feedback.
5. Full `python tests/run_all.py` → must be ALL GREEN (if not: skill `run-tests` loop). 6. Commit (Conventional Commits). 7. Repeat per small unit.

All tests live in `/tests` (layout and config: `tests/README.md`).

## Test pyramid
| Level | Where | Tools |
|---|---|---|
| Unit (domain, use cases with fake ports) | `tests/backend/unit` | pytest |
| Integration (REST, WS, DB, Redis) | `tests/backend/integration` | httpx, `WebSocketTestSession`, fakeredis, test DB |
| Concurrency | `tests/backend/concurrency` | asyncio.gather |
| Frontend unit/component | `tests/frontend/**/*.test.tsx` | vitest, RTL |
| Load smoke | `tests/backend/load` | locust (1000 users) |

## Standards
- Naming: `test_<unit>_<scenario>_<expected>`. One behavior per test. No sleeps; use polling helpers.
- Backend coverage gate ≥ 80% (`--cov-fail-under=80`). Frontend: critical paths covered (seat map, WS hook).
- Never delete/skip a failing test to pass the gate. Fix cause.
- Commit small and atomic; message explains the *why* in the body when non-obvious.
