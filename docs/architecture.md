# Arquitectura

## Visión general

Sistema de reserva de vuelos en tiempo real: un **monolito modular hexagonal** desplegable como una sola
unidad, con límites claros (contextos `flights`, `seats`, `bookings`, `realtime`) preparados para extraerse
como servicios si el dominio crece.

```mermaid
flowchart LR
  subgraph Cliente
    Web[React SPA · TanStack Query · Router]
  end
  subgraph Backend[FastAPI · monolito modular]
    API[Routers REST + WebSocket]
    App[Casos de uso]
    Dom[Dominio + Puertos]
    Infra[Adaptadores]
  end
  Web -- "REST (httpx/fetch)" --> API
  Web <-- "WebSocket (snapshot + deltas)" --> API
  API --> App --> Dom
  App --> Infra
  Infra --> PG[(PostgreSQL · verdad)]
  Infra --> Redis[(Redis · locks, pub/sub, cache)]
  Redis -- pub/sub fan-out --> API
```

## Capas (regla de dependencias)

```
api → application → domain ← infrastructure
```

- **domain/**: entidades y objetos de valor (`Flight`, `Seat`, `Booking`, `CardDetails`), errores de
  negocio y **puertos** (`Protocol`): `FlightRepository`, `SeatLockStore`, `EventPublisher`,
  `PaymentGateway`, `BookingRepository`. No importa frameworks.
- **application/**: casos de uso (`SearchFlights`, `GetSeatMap`, `LockSeat`, `ReleaseSeat`,
  `ConfirmBooking`, `GetOccupancy`, `UpdateFlightStatus`). Reciben los puertos por constructor
  (inversión de dependencias).
- **infrastructure/**: adaptadores concretos: `SqlFlightRepository`, `RedisSeatLockStore` (scripts Lua),
  `RedisEventBroker` (pub/sub + `seq`), `SqlBookingRepository`, `MockPaymentGateway`, `LockSweeper`,
  `BookedSetRebuilder`, `RateLimiter`.
- **api/**: routers REST, WebSockets, DTOs Pydantic y **único lugar de cableado** (`deps.py`). Los
  routers no tienen lógica de negocio. `api/admin.py` publica los endpoints de prueba y
  `admin_guard.py` protege sus peticiones.
- **application/admin/**: casos de uso de administración que reutilizan los mismos puertos y adaptadores
  de reservas y bloqueos; `DemandSimulator` mantiene las simulaciones mientras vive el proceso de API.

## Panel de administración de pruebas (Fase 7)

La interfaz `/admin` y `/admin/flights/:id` no aparece en la navegación pública. Sus endpoints
`/api/admin/*` exigen `X-Admin-Token`, comparado en tiempo constante con `ADMIN_TOKEN`; `ADMIN_ENABLED`
permite deshabilitarlos y hace que respondan 404. Los valores del entorno de desarrollo están en
`.env.example`. Este token compartido es una barrera para una herramienta de pruebas, no autenticación
adecuada para producción. Mantén `ADMIN_ENABLED=false` en producción.

Las operaciones admin usan los puertos de reservas, locks y eventos ya existentes, por lo que la lista
pública, el mapa y el dashboard reciben los eventos ordinarios. `reset` elimina las reservas y locks del
vuelo y publica `flight.resync` para que los clientes vuelvan a solicitar su snapshot. La simulación es
en memoria, con una instancia por proceso y como máximo una simulación por vuelo en ese proceso; no se
coordina entre workers o réplicas.

## Estado automático "Ya salió" (Fase 8)

`departure_at` y `delay_minutes` determinan el instante efectivo de salida. Todos los instantes se
persisten en UTC con zona horaria; `APP_TIMEZONE=America/Bogota` rige el día de búsqueda y el formato
que ve el usuario. La hora del servidor es la autoridad: la UI informa el estado, pero no decide si una
operación se puede reservar.

La protección opera en dos capas:

1. `EnsureFlightBookable` comprueba cada operación de escritura frente al instante efectivo; por eso un
   bloqueo o una confirmación rechaza `FLIGHT_DEPARTED` aunque el scheduler aún no haya actualizado la fila.
2. `FlightDepartureScheduler` hace catch-up al iniciar y revisa vuelos cada `DEPARTURE_CHECK_INTERVAL_MS`.
   Cambia `SCHEDULED`, `DELAYED` o `SOLD_OUT` a `DEPARTED` con un compare-and-set SQL condicionado al
   estado y a la salida/retraso observados. Solo la instancia que cambia una fila limpia los locks y
   publica `flight.updated`, `flight.resync{reason:"departed"}` y `flight.occupancy`.

El compare-and-set permite ejecutar un scheduler por instancia sin duplicar la limpieza ni los eventos.
`CANCELLED` no pasa a `DEPARTED`; una vez marcado, el estado es terminal salvo el endpoint admin de
pruebas `reschedule`, que fija una nueva salida futura, demora cero y estado `SCHEDULED`. Esa excepción
no es una operación pública de producción.

### Principios SOLID aplicados

| Principio | Dónde se ve |
|---|---|
| **S** (responsabilidad única) | Los routers solo hablan HTTP; los casos de uso orquestan; los repos persisten. |
| **O** (abierto/cerrado) | Añadir un `PaymentGateway` real no toca `ConfirmBooking`. |
| **L** (Liskov) | `FakeSeatLockStore` y `RedisSeatLockStore` pasan la **misma suite de contrato**. |
| **I** (segregación) | Puertos pequeños: `SeatLockStore`, `EventPublisher`, `Clock`, `PaymentGateway`. |
| **D** (inversión) | Los casos de uso dependen de `Protocol`s; el cableado vive en `api/deps.py`. |

## Modelo de datos

```mermaid
erDiagram
  FLIGHTS ||--o{ BOOKINGS : tiene
  BOOKINGS ||--|{ BOOKING_SEATS : incluye
  FLIGHTS {
    string id PK
    string origin
    string destination
    timestamptz departure_at
    int price
    string status
    int delay_minutes
    int seat_rows
    string seat_cols
  }
  BOOKINGS {
    string id PK
    string code UK
    string flight_id FK
    string passenger_name
    string passenger_email
    int total
    string source
    timestamptz created_at
  }
  BOOKING_SEATS {
    int id PK
    string booking_id FK
    string flight_id FK
    string seat_number
  }
```

- Los **asientos no se almacenan** como entidades: el estado se deriva de `lock (Redis) ∪ booked (Postgres)`.
- `UNIQUE(flight_id, seat_number)` en `booking_seats` es la **última línea de defensa** contra la doble reserva.
- `bookings.code` es único (`FB-` + 6 caracteres de un alfabeto sin ambigüedad).

## Concurrencia: cómo se evita la doble reserva

```mermaid
sequenceDiagram
  participant U as Usuario
  participant API
  participant R as Redis (Lua)
  participant PG as Postgres
  U->>API: POST /seats/12A/lock (X-Session-Id)
  API->>R: EVAL lock-if-not-booked (atómico, SET NX PX + ZADD)
  R-->>API: expires_at o error (SEAT_LOCKED/BOOKED/MAX)
  API-->>U: 200 / 409 / 422
  Note over R: TTL 7 min. Si el cliente no compra, el sweeper publica seat.released(expired)
  U->>API: POST /bookings {seats, pago}
  API->>R: verificar que cada seat sigue bloqueado por esta sesión
  API->>API: cobrar (mock)
  API->>PG: INSERT booking + seats (una transacción)
  PG-->>API: OK | IntegrityError → 409 SEAT_BOOKED
  API->>R: SADD booked, DEL lock
  API-->>U: 201 {code, ticket}
```

Cuatro garantías:

1. **Atomicidad del lock**: `SET NX PX` + chequeo del set `booked` dentro de un **script Lua** → exactamente
   un ganador entre N intentos concurrentes.
2. **Verificación de propiedad** antes de cobrar → no se cobra si el lock expiró (`LOCK_EXPIRED 410`).
3. **Restricción única en Postgres** → aunque dos transacciones pasaran las capas anteriores, solo una
   inserta la fila.
4. **Sweeper** (cada `SWEEPER_INTERVAL_MS`): libera locks vencidos y emite `seat.released(expired)`.

La suite `tests/backend/concurrency/` lo verifica: 50 locks concurrentes → 1 éxito y 49×409; dos sesiones
confirman el mismo asiento → una sola fila; confirmar tras expirar → 410; orden de `seq` creciente.

## Tiempo real: snapshot + deltas con `seq`

- Cada vuelo tiene un canal Redis `flight:{id}` y un contador `seq` (INCR) que crece monótonamente.
- Al conectarse a `WS /ws/flights/{id}` el cliente recibe un **snapshot** (estados + ocupación + `seq`).
- Después recibe **deltas** (`seat.locked`, `seat.released`, `seat.booked`, `flight.occupancy`,
  `flight.updated` y `flight.resync`).
- **Resincronización**: si el `seq` salta más de +1 o el socket se reconecta, el cliente descarta los deltas
  y pide un snapshot nuevo (evita divergencias).
- El servidor **nunca** envía el `session_id` del dueño del lock a otros clientes: cada uno compara contra
  su propia selección.
- La **ocupación** se emite con *coalescing* (`OCCUPANCY_COALESCE_MS`, por defecto 250 ms) para no inundar
  de eventos ante ráfagas de bloqueos.

```mermaid
sequenceDiagram
  participant A as Cliente A
  participant API
  participant R as Redis pub/sub
  participant B as Cliente B
  A->>API: lock 12A
  API->>R: PUBLISH flight:{id} {type: seat.locked, seq}
  R-->>API: fan-out a todas las instancias
  API-->>A: seat.locked
  API-->>B: seat.locked (sin session_id)
```

## Decisiones clave y trade-offs

| Decisión | Por qué | Trade-off |
|---|---|---|
| **FastAPI** | Async nativo, WebSockets, OpenAPI gratis, tipado Pydantic. | Ecosistema menor que Django para CRUD clásico. |
| **Redis para locks + pub/sub** | Atomicidad y TTL O(1); fan-out horizontal sin memoria compartida. | Un componente más; si cae, los locks se pierden (se reconstruyen, ver abajo). |
| **Postgres como verdad** | Restricción única = garantía dura de no doble reserva. | Escrituras de reserva pasan por la DB. |
| **Sin asientos en la DB** | Se derivan de lock ∪ booked; evita 180 filas por vuelo y escrituras masivas. | El mapa se calcula en cada snapshot (barato con sets). |
| **TanStack Query** | Estado del servidor con caché; los eventos WS parchean la caché. | Curva de aprendizaje; no se duplica estado en `useState`. |
| **Tipos desde OpenAPI** (`make types`) | Front y back no divergen; DTOs generados. | Requiere regenerar al cambiar la API. |
| **Pago simulado** | Fuera de alcance integrar un proveedor real. | No valida tarjetas de verdad. |

### ¿Qué pasa si Redis se reinicia?

- Los **locks** son efímeros por diseño (TTL); si se pierden, el usuario reintenta bloquear.
- El set `flight:{id}:booked` se **reconstruye desde Postgres** al arrancar (`BookedSetRebuilder`).
- El **sweeper** limpia locks fantasma tras el reinicio.

## Dependencias añadidas y su justificación

Todas las del stack fijado en `AGENTS.md` (§2). No se añadieron dependencias fuera de la guía: el backend usa
FastAPI/SQLAlchemy/Alembic/redis/aiosqlite/fakeredis/locust; el frontend usa React/TypeScript/Vite/Tailwind/
TanStack Query/React Router/vitest. La validación de email se hace con regex para no introducir
`email-validator` como dependencia nueva.

## Límites conocidos

- **API pública sin autenticación**: identidad por `X-Session-Id` (UUID de `sessionStorage`), suficiente
  para el prototipo. El token del panel admin solo protege la herramienta de pruebas y no reemplaza
  autenticación de producción.
- **Un solo host** en la prueba de carga; para picos agudos ver `docs/scaling.md` (réplicas + balanceador).
- **Tema oscuro** fuera de alcance (solo tema claro con tokens).
