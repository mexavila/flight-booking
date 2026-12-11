---
name: docs-deliverables
description: Use to write or update README.md, docs/architecture.md, docs/ia.md and docs/scaling.md (mandatory deliverables, in Spanish).
---
# Skill: docs-deliverables (write in Spanish)

## README.md
1. Resumen del proyecto + enlace a `docs/`.
2. Ejecución local: `cp .env.example .env && docker compose up --build` (+ sin Docker: `make dev-api`, `make dev-web`).
3. URLs: web `:5173`, API `:8000/docs`. Datos demo: `make seed`.
4. Diagrama Mermaid breve de arquitectura. Cómo probar tiempo real con 2 pestañas.

## docs/architecture.md
Diagrama Mermaid (cliente ↔ API ↔ WS ↔ Redis ↔ Postgres) · Justificación: **monolito modular hexagonal** (un equipo, 1 día, 1000 usuarios, límites claros para extraer servicios) · Concurrencia: Redis `SET NX PX` + Lua + `UNIQUE` en Postgres + sweeper · Estado en tiempo real: snapshot + deltas con `seq` · Decisiones clave: FastAPI, Redis pub/sub, TanStack Query, Tailwind tokens, tipos compartidos desde OpenAPI · Trade-offs y límites.

## docs/ia.md
1. Herramientas y modelos usados (nombre + versión). 2. Prompts clave (copiar de `.agents/ai-log.md`).
3. Casos donde la IA erró y cómo se corrigió (criterio propio). 4. Impacto: tiempo ahorrado y áreas de mayor valor.
Source of truth: `.agents/ai-log.md` — keep it updated on every notable AI contribution.

## docs/scaling.md
Keep aligned with the template in the repo; update bottlenecks after any load test.

## Rules
Honest and specific; no marketing text. Every claim in docs must match the code.
