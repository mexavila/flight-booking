# Triggers — Context Discovery Protocol

You can read files and run commands. Before acting, make sure you have the right context.
Do not guess: look it up.

## At session start (new chat, new tool, resumed work)
1. Read `AGENTS.md`, then `GUIA.md` (§0 Resume protocol).
2. Verify the pointer against git state and a full test run; fix any mismatch in `GUIA.md` before coding.
3. Continue with the first `[ ]`/`[~]` step. Do not skip ahead or start another phase while the current one is not green.

## When entering a directory
Before operating in `backend/`, `frontend/`, `shared/` or `docs/`:
1. List it, and check for a local `README.md`, `AGENTS.md` or `CONTRIBUTING.md`.
2. If it exists, read it. Follow its naming, structure and procedures.

## When starting a task → load the matching skill FIRST
| Task type | Load before acting |
|---|---|
| Any new feature / change request | `skills/analyze-first/SKILL.md` |
| Endpoint, service, repository, migration | `skills/backend-fastapi/SKILL.md` + `patterns/architecture-solid.md` |
| React component, hook, page, WS client | `skills/frontend-react/SKILL.md` + `design/design-system.md` |
| Seat lock, booking, expiry, race conditions | `skills/realtime-seat-locking/SKILL.md` + `patterns/realtime-events-contract.md` |
| Writing tests, committing, branching | `skills/testing-git-workflow/SKILL.md` + `tests/README.md` |
| Dependencies, Docker, DB, env errors | `skills/setup-environment/SKILL.md` |
| Running tests, any test/build failure | `skills/run-tests/SKILL.md` |
| README, architecture.md, ia.md, scaling.md | `skills/docs-deliverables/SKILL.md` |
| Any visual/UI decision | `design/design-system.md` |

## When about to change code
1. Am I on a `feature/*` branch? If not → create it (`git switch -c feature/<short-name>`).
2. Did the user approve the plan? If not → stop after the analysis.
3. Is there a failing/new test for this change? Write it first, in `/tests`.

## When touching an API, event or DTO
Read `patterns/realtime-events-contract.md`. Update it, update Pydantic models, run `make types`.

## When errors occur
0. Test/build/lint failure → follow `skills/run-tests/SKILL.md` (fix → re-run all). Do NOT advance until green.
1. Capture the exact error message and the command that produced it.
2. Check: `make logs`, test output, `docker compose ps`, migration state (`alembic current`).
3. Look in the matching skill's "Troubleshooting" section.
4. Fix the root cause, re-run the failing test, then the full `python tests/run_all.py`. Never silence a test or catch-all an exception to "fix" it.
5. If the same error repeats twice, stop and ask the user with what you tried.

## When uncertain
Valid options, field names, event types, colors, or whether an action is allowed:
- Query the repo (`grep`, contract doc, design system, plan) instead of inventing.
- If still unknown, ask ONE concise question with a recommended default.

## Before committing (always)
`python tests/run_all.py` = ALL GREEN → `git status` clean of junk → Conventional Commit message → update `.agents/ai-log.md` if AI produced notable code.

## Trigger phrases from the user
| User says | Do |
|---|---|
| "continúa" / "continue" / "retoma" | Run `/continue` (GUIA resume protocol) |
| "analiza" / "analyze" | Run analysis only; do not edit files |
| "implementa" / "implement" | Follow plan; branch → code → tests → check → commit |
| "revisa" / "review" | Read-only review against SOLID, DoD, design tokens |
| "prueba" / "test" / "ejecuta las pruebas" | Run `skills/run-tests`: run all, fix failures, re-run until green |
| "docs" | Run `skills/docs-deliverables` |
| "escala" / "scale" | Read/update `docs/scaling.md` |
