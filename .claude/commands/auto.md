---
description: Fully autonomous: finish the whole project from the current point
---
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
$ARGUMENTS
