---
name: run-tests
description: Use to run ALL tests from /tests, and whenever tests fail. Runs, diagnoses, fixes, re-runs; never advance until everything is green.
---
# Skill: run-tests (test → fix → re-test gate)

All tests live in `/tests` (see `tests/README.md`). One command runs them all:
```bash
python tests/run_all.py            # full gate: lint + api + web + build   (same as `make test`)
python tests/run_all.py --only api # fast loop on one step (lint | api | web | build)
python tests/run_all.py --only api -k <name>   # a single failing test
```
Logs: `tests/reports/<step>.log`. Verdict: last line says `ALL GREEN` or `NOT GREEN`.

## WHEN to run (mandatory)
- After finishing any code change, before every commit.
- Before starting the next task, user story or phase of `GUIA.md`.
- When the user says "prueba", "ejecuta las pruebas", "test", "verifica".

## THE GATE
You may NOT commit, start the next task/phase, or tell the user "done" until the **last full run**
(`python tests/run_all.py`, no `--only`) is `ALL GREEN`. A green partial run does not count.

## Loop when something fails
1. **Read** the log in `tests/reports/<step>.log`. Take the FIRST error (later ones are often consequences).
2. **Reproduce** narrowly: `python tests/run_all.py --only <step> -k <test_name>`.
3. **Diagnose the root cause.** Classify it: (a) bug in code, (b) test is wrong/outdated, (c) environment
   (missing dependency, migration, service down, wrong config), (d) flaky/timing. Say which one in one line.
4. **Fix the cause**, not the symptom. If the test is wrong, fix the test and state why the expectation was wrong.
   For (d), remove the timing dependency (poll with timeout, inject a `Clock`); run the test 3× to prove it is stable.
5. **Re-run** the failing step, then the **full** `python tests/run_all.py` (a fix can break other things).
6. **Repeat** until `ALL GREEN`.

## Forbidden "fixes"
Skipping/`xfail`/deleting a test · weakening an assertion · lowering the coverage threshold · mocking away the unit
under test · blanket `try/except` · `--no-verify` · editing `run_all.py` to ignore a failure.

## Escalation (still no advancing)
If the same failure survives 3 genuinely different fix attempts: STOP and report to the user:
error text, what you tried, your best hypothesis, and what you need. Do not move on or commit.

## Environment checklist (type c)
- Dependencies: `pip install -r backend/requirements.txt` · `npm install` (repo root).
- Integration tests use fakeredis/test DB; if a real service is needed: `docker compose up -d postgres redis`.
- Migrations: `cd backend && alembic upgrade head`.
- Frontend tests not found → check `include` in `frontend/vite.config.ts` and that files are in `tests/frontend/`.
- Backend tests not found → check `testpaths` in `backend/pyproject.toml`.

## Final report (after green)
```
Tests: ALL GREEN
- lint: pass · api: N tests, coverage X% · web: N tests · build: pass
- Failures fixed this session: <short list: error → cause → fix>
```
