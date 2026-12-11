# /tests — the ONLY place for tests

All automated tests live here, for backend and frontend. Do not create `tests/` or `*.test.*` files inside `backend/` or `frontend/`.

```
tests/
├── run_all.py            # one command to run everything (see below)
├── reports/              # logs of the last run (git-ignored)
├── backend/              # pytest
│   ├── conftest.py       # shared fixtures: fakeredis, test DB, AsyncClient, short LOCK_TTL
│   ├── unit/             # domain + use cases with fake ports
│   ├── integration/      # REST, WebSocket, DB, Redis
│   ├── concurrency/      # double-booking, expiry, ordering (asyncio.gather)
│   └── load/             # locustfile.py (1000 users), only with --load
└── frontend/             # vitest + React Testing Library
    ├── setup.ts          # jest-dom matchers, mock WebSocket
    ├── components/       # Seat, SeatMap, FlightCard...
    ├── hooks/            # useWebSocket, useSeatMap...
    └── features/         # flows: search → select seat → checkout
```

## Run
```bash
python tests/run_all.py                    # full gate: lint + api + web + build
python tests/run_all.py --only api         # backend only
python tests/run_all.py --only web         # frontend only
python tests/run_all.py --only api -k seat # filter by name
python tests/run_all.py --load             # include load smoke test
```
`make test` / `make check` call the same script. Logs: `tests/reports/<step>.log`.

## Required config (so tests can live outside backend/ and frontend/)
**Root `package.json`** (already provided) uses npm workspaces so `tests/frontend` resolves
dependencies from the hoisted root `node_modules`. Install once with `npm install` at the repo root.

**`backend/pyproject.toml`**
```toml
[tool.pytest.ini_options]
testpaths = ["../tests/backend"]
pythonpath = ["."]
asyncio_mode = "auto"
markers = ["load: load tests, excluded by default"]
addopts = "-m 'not load'"
```

**`frontend/vite.config.ts`**
```ts
import path from "node:path";
export default defineConfig({
  // ...plugins
  resolve: { alias: { "@": path.resolve(__dirname, "src") } },
  server: { fs: { allow: [".."] } },
  test: {
    environment: "jsdom",
    include: ["../tests/frontend/**/*.test.{ts,tsx}"],
    setupFiles: ["../tests/frontend/setup.ts"],
    globals: true,
  },
});
```
Frontend tests import app code via the `@/` alias (e.g. `import { Seat } from "@/features/seats/Seat"`).

## Conventions
- Backend: `test_<unit>_<scenario>_<expected>`, files `test_*.py`. Frontend: `<Name>.test.tsx`.
- Mirror the source structure (`tests/backend/unit/seats/test_lock_seat.py` ↔ `app/application/seats/lock_seat.py`).
- No fixed `sleep`; poll with timeout. Tests must be independent and runnable in any order.
- Backend coverage gate ≥ 80%.
