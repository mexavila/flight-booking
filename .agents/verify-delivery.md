# Delivery verification (PDF §6 documents + §7 checklist)

Rubric used by the prompts below. Rule: **a check is PASS only with evidence** (command output, test name, `file:line`).
No evidence = not PASS. If something cannot be executed here (no browser, no Docker), mark it `MANUAL` and give exact steps.
Verify mode is **read-only**: run commands, but do not edit files.

## A. Mandatory documents
**docs/ia.md** (PDF 6.1) — all four sections present, specific and honest:
1. Tools: name + version/model of every AI tool really used.
2. Prompts and use cases: key prompts for code generation, architecture design and tests (at least one example of each).
3. Refactoring / own judgment: real cases where the AI was wrong or suboptimal, what was wrong, how it was fixed (before/after). Cross-check with `.agents/ai-log.md` and `git log`; generic or invented cases = FAIL.
4. Impact: estimated time saved and areas of most value.
Also FAIL on placeholders (`TODO`, `(none yet)`, empty sections).

**docs/architecture.md** (PDF 6.2) — each claim must match the code:
- Diagram (Mermaid, valid syntax, renders) with client, server, WebSocket/SSE, database (and Redis).
- Justification of the chosen pattern (modular monolith / hexagonal).
- Concurrency & real-time: seat-lock mechanism and double-booking prevention. Verify against code: Lua scripts, TTL value, sweeper, `UNIQUE(flight_id, seat_number)`, event names and `seq` vs `.agents/patterns/realtime-events-contract.md`.
- Key technical decisions: libraries, protocols, persistence/cache strategy.
- Mentions the later improvements that exist in the code (admin panel, DEPARTED status, checkout validation) and the Bogotá timezone rule.

**README.md** (PDF §5) — (1) run instructions that really work, (2) architecture diagram or short explanation, (3) project summary + link to `docs/`. Also explains the extra root files (AGENTS.md, GUIA.md, .agents/, tests/, scripts/).

**Structure** — `backend/`, `frontend/`, `shared/`, `docs/ia.md`, `docs/architecture.md`, `README.md` exist. No `node_modules`, `.venv`, `.env` with secrets, build output or `tests/reports` committed.

## B. Checklist (PDF §7) — how to prove each item
| # | Item | Evidence required |
|---|---|---|
| 1 | Backend compiles/runs with no console errors | Start it (docker compose or dev); capture logs, no `ERROR`/`Traceback`; `GET /health` = 200; `/docs` loads; `python tests/run_all.py` ALL GREEN |
| 2 | Frontend shows flights and the interactive seat map | `npm run build` OK; component tests pass; if a browser tool exists, load `/` and `/flights/:id`; else `MANUAL` with steps |
| 3 | Seat selection syncs between two tabs | Automated two-client WebSocket test exists and passes (name it); plus manual 2-tab script from README (`MANUAL` if no browser) |
| 4 | Lock time limit handled | Expiry test with short TTL passes; TTL constant in config; sweeper emits `seat.released(expired)`; UI countdown exists |
| 5 | README has detailed install/run steps | Clone the repo into a temp dir and follow the README **literally**; record every missing/incorrect step and the time it took |
| 6 | `docs/ia.md` and `docs/architecture.md` complete | Section A fully satisfied |
| 7 | Clean code, error handling, separation of concerns | `ruff`, `mypy`, `eslint`, `tsc` clean; coverage ≥ 80%; no `TODO/FIXME`, `print(`, `console.log`, commented-out code; layering (`grep` that `domain/` imports no FastAPI/SQLAlchemy/Redis; routers contain no business logic); one consistent error shape; no secrets in git history |
| 8 | Ready for the 30-min defense | `docs/sustentacion.md` exists (pitch, demo script, ≥10 Q&A); answers consistent with the code; list weak spots a reviewer could attack |

Also check: `GUIA.md §12` boxes match reality (untick anything unproven); every PDF user story (US1–US4) has a passing test.

## C. Report format
1. Table: `ID | Requirement | PASS/FAIL/PARTIAL/MANUAL | Evidence | Fix`.
2. Gaps by severity: **Blocker** (breaks a PDF requirement or run instructions), **Major**, **Minor**.
3. Manual steps left for the human (exact clicks/commands).
4. One-line verdict: READY / NOT READY.

---
## PROMPT 1 — Verify (read-only)
```
Modo VERIFICACIÓN de entrega, solo lectura: no modifiques archivos. Lee AGENTS.md, GUIA.md y .agents/verify-delivery.md y aplícalo completo.
Verifica (A) docs/ia.md, docs/architecture.md y README.md contra el PDF (docs/enunciado.pdf si existe) y contra el código real, y
(B) los 8 puntos del checklist de entrega. Ejecuta los comandos necesarios (python scripts/setup.py, python tests/run_all.py,
arranque del backend, build del frontend, clon limpio para probar el README). Cada resultado necesita evidencia (comando + salida o archivo:línea);
sin evidencia no es PASS. Lo que no puedas probar aquí (navegador, Docker) márcalo MANUAL con los pasos exactos.
Entrega el reporte en el formato de la sección C: tabla, brechas por severidad (Blocker/Major/Minor), pasos manuales y veredicto LISTO/NO LISTO.
```

## PROMPT 2 — Fix what Prompt 1 found
```
Corrige los hallazgos Blocker y Major del reporte de verificación (y los Minor si son triviales), en la rama feature/delivery-fixes.
Reglas de AGENTS.md: tests primero en /tests, skill run-tests hasta ALL GREEN, commit por corrección, actualiza GUIA.md.
No inventes contenido: docs/ia.md solo con usos reales de IA (ai-log.md, git log). Al terminar vuelve a ejecutar la verificación
completa (Prompt 1) y repite hasta que no queden Blocker ni Major. Entrega el nuevo reporte y los pasos manuales pendientes.
```
