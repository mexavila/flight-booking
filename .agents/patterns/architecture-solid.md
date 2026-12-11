# Architecture & SOLID patterns

## Style: modular monolith, hexagonal (ports & adapters)
Why: one deployable, clear boundaries, easy to split later (see `docs/scaling.md`).
Modules (bounded contexts, each with domain/application/infrastructure/api): `flights`, `seats`, `bookings`, `realtime`.

```mermaid
flowchart LR
  Web[React SPA] -- REST --> API[FastAPI]
  Web <-- WebSocket --> API
  API --> App[Application use cases]
  App --> Domain[Domain + Ports]
  App --> Redis[(Redis: locks, pub/sub)]
  App --> PG[(PostgreSQL)]
  Redis -- pub/sub --> API
```

## SOLID — how it applies here
| Principle | Rule in this repo | Example |
|---|---|---|
| **S**ingle responsibility | Routers = HTTP only; use cases = business flow; repos = persistence | `LockSeat` does not publish via raw Redis, it calls `EventPublisher` |
| **O**pen/closed | Extend via new adapters/strategies, don't edit use cases | New `PaymentGateway` adapter; `MockPaymentGateway` first |
| **L**iskov | Any adapter honors its port contract incl. errors | `FakeSeatLockStore` and `RedisSeatLockStore` pass the same contract tests |
| **I**nterface segregation | Small ports | `SeatLockStore`, `BookingRepository`, `EventPublisher`, `Clock`, `PaymentGateway` |
| **D**ependency inversion | Use cases depend on `Protocol`s in `domain/ports.py`; wiring only in `api/deps.py` | Inject `Clock` for testable TTL |

## Patterns to use (and only these)
- **Repository** for Postgres access. **Unit of Work** = one async session per request/use case.
- **Strategy/Adapter** for payment, lock store, event broker.
- **Pub/Sub + Observer** for realtime fan-out (broker → WS connection manager).
- **Snapshot + delta** for client state sync.
- **DTO mapping** at API boundary (Pydantic); domain entities are plain dataclasses.

## Anti-patterns (reject in review)
Business logic in routers or React components · ORM models leaking to API · global mutable state for seat truth ·
`except Exception: pass` · God "services.py" · duplicated DTOs between front/back.
