# Prompts to give any AI (copy/paste)

Claude Code can use the slash commands in `.claude/commands/` (`/continue`, `/phase`, `/implement`, `/test`, `/review`).
Other tools (Cursor, Cline, Copilot, Codex, Gemini, ChatGPT-with-repo) have no such commands: paste the text instead.

## 1. Start or resume (always safe; analysis only, waits for approval)
```
Read AGENTS.md and then GUIA.md at the repo root and follow GUIA.md §0 (Resume protocol): run `python scripts/setup.py`
and `python tests/run_all.py`, check the git state, reconcile the CURRENT POINTER with reality, and analyze the next
unfinished step using .agents/skills/analyze-first. Do not write code yet: show the analysis and wait for my approval.
```

## 2. Approve one step
```
Approved. Implement the step following AGENTS.md rules: feature branch, tests first in /tests, run-tests skill until ALL GREEN,
update GUIA.md (checkbox, CURRENT POINTER, session log), commit.
```

## 3. Autonomous: run the whole current phase
```
Approved for the whole current phase. Execute all unfinished steps of the CURRENT phase in GUIA.md in order without asking between
steps (tests in /tests, run-tests green-gate after each, update GUIA.md and commit each step). Stop only if a failure survives 3
different fix attempts, a decision outside GUIA.md §3 is required, or you need something listed under "ASK the user first" in
.agents/skills/setup-environment. At the end, report the phase-gate manual checks and wait before merging.
```

## 4. Only run tests / fix
```
Follow .agents/skills/run-tests: run `python tests/run_all.py`, fix every failure at its root cause, re-run everything until ALL GREEN.
```

## 5. Before delivering
```
Review the whole repo against the PDF checklist (GUIA.md §12), AGENTS.md §8 and docs/ requirements. List gaps by severity. Do not edit.
```

## 6. AUTÓNOMO TOTAL: todo el proyecto de principio a fin (también sirve para reanudar si la sesión se corta)
```
Modo AUTÓNOMO TOTAL. Aprobado de antemano: no esperes mi confirmación entre pasos ni entre fases.

1. Lee AGENTS.md y luego GUIA.md. Sigue GUIA.md §0 (protocolo de reanudación): ejecuta `python scripts/setup.py` y
   `python tests/run_all.py`, revisa git, concilia el CURRENT POINTER con la realidad y continúa desde el primer paso pendiente.
2. Ejecuta TODOS los pasos pendientes de todas las fases, en orden, hasta terminar la Fase 6 y el checklist final (GUIA.md §12).
3. Por cada paso: análisis breve (analyze-first, sin esperar respuesta) → verificar rama feature/* de la fase → tests primero en /tests
   → código → skill run-tests hasta ALL GREEN → marcar el paso en GUIA.md (checkbox, CURRENT POINTER, §14 log) → commit.
4. Gate de tests: si algo falla, diagnostica la causa raíz, corrige y repite TODO. No avances con tests en rojo. Prohibido saltar tests,
   debilitar asserts o bajar la cobertura.
5. Fin de fase: los chequeos manuales del "phase gate" (dos pestañas, etc.) no puedes hacerlos a mano; verifícalos con tests
   automáticos equivalentes (dos clientes WebSocket, etc.) y anótalo en el log. Con todo en verde, haz `git merge --no-ff` a main y sigue con la siguiente fase.
6. Decisiones: usa GUIA.md §3. Si falta una decisión menor, elige la opción más simple coherente con AGENTS.md, regístrala en GUIA.md §13
   y continúa. No me hagas preguntas salvo los casos de parada.
7. Actualiza `.agents/ai-log.md` con prompts, errores de la IA corregidos y tiempo estimado; de ahí saldrá docs/ia.md.
8. Docs finales (Fase 6): README.md, docs/architecture.md, docs/ia.md, docs/scaling.md (con resultados de la prueba de carga) y docs/sustentacion.md.

PARA y repórtame (sin seguir) solo si: (a) un fallo sobrevive 3 intentos distintos de arreglo; (b) necesitas algo de "ASK the user first"
en .agents/skills/setup-environment (instalaciones globales, dependencias nuevas fuera de GUIA, borrar datos); (c) falta Docker/credencial
que bloquea un paso y no tiene alternativa; (d) el contexto se está agotando: en ese caso deja GUIA.md y el commit al día para poder reanudar.

Al terminar entrega: resumen por fase, resultado final de `python tests/run_all.py`, cobertura, decisiones tomadas (§13),
pendientes y cómo ejecutar el proyecto.
```
