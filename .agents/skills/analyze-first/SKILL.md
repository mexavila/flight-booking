---
name: analyze-first
description: Use BEFORE implementing any feature or change. Produces a read-only analysis and plan, then waits for approval.
---
# Skill: analyze-first

## Steps
1. Restate the goal in 1-2 lines (step id such as P2.3 from `GUIA.md`).
2. Read only what is needed: contract doc, the module(s) involved, existing tests.
3. Output exactly this template:
```
## Analysis
Goal: ...
Affected: backend/..., frontend/..., shared/...
Contracts changed: REST / WS events / DB (yes/no + which)
Concurrency risk: (none | describe)
## Plan
1. ... (each step ≤ 1 line, ordered, test-first)
## Tests
- unit: ...  - integration: ...  - concurrency: ...  - frontend: ...
## Risks / Open questions
- ... (propose a default for each)
```
4. STOP. Wait for "implementa/approved". Do not edit files during analysis.

## Rules
- Prefer the smallest change that satisfies the story.
- If the plan needs a new dependency, pattern or service not in AGENTS.md §2, flag it as a question.
