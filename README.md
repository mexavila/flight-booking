# Sistema de reserva de vuelos en tiempo real

Prototipo de aerolínea: búsqueda de vuelos, mapa de asientos en vivo, bloqueo temporal de asiento
(7 minutos), confirmación de compra con pago simulado y tablero de ocupación en tiempo real.

Retos centrales:

- **Nunca permitir doble reserva**, incluso con cientos de usuarios compitiendo por el mismo asiento.
- **Sincronización instantánea** entre clientes (varias pestañas / navegadores) mediante WebSockets.
- Soportar **1000 usuarios concurrentes** (ver [`docs/scaling.md`](docs/scaling.md)).

Documentación:

| Documento | Contenido |
|---|---|
| [`docs/architecture.md`](docs/architecture.md) | Arquitectura, decisiones y trade-offs |
| [`docs/ia.md`](docs/ia.md) | Uso de IA: herramientas, prompts y correcciones |
| [`docs/scaling.md`](docs/scaling.md) | Escalamiento y **resultados de la prueba de carga** |
| [`docs/sustentacion.md`](docs/sustentacion.md) | Guion para la defensa de 30 minutos |

---

## Arquitectura en una imagen

```mermaid
flowchart LR
  Web[React SPA<br/>:5173] -- REST --> API[FastAPI<br/>:8000]
  Web <-- WebSocket --> API
  API --> App[Casos de uso<br/>hexagonal]
  App --> Redis[(Redis<br/>locks + pub/sub)]
  App --> PG[(PostgreSQL<br/>fuente de verdad)]
  Redis -- pub/sub --> API
```

- **Monolito modular hexagonal**: `domain` (entidades, puertos) → `application` (casos de uso) →
  `infrastructure` (Postgres, Redis) → `api` (REST + WebSockets).
- Estado del asiento = **lock en Redis (TTL)** ∪ **reserva en Postgres**. La verdad final es Postgres.
- **Sin doble reserva en tres capas**: scripts Lua atómicos en Redis, verificación de propiedad antes de
  cobrar, y `UNIQUE(flight_id, seat_number)` en Postgres como última línea de defensa.

---

## Ejecutar el proyecto

Requisitos: Docker Desktop (con Docker Compose). Opcional para desarrollo sin Docker: Python 3.11+ y Node 20+.

### Opción A — todo con Docker (recomendado)

```bash
cp .env.example .env          # Windows PowerShell: Copy-Item .env.example .env
docker compose up --build
```

Al arrancar, el contenedor `api` ejecuta automáticamente: **migraciones Alembic → seed → uvicorn**
(8 workers). No hay que crear tablas ni datos a mano.

| Servicio | URL |
|---|---|
| Web | http://localhost:5173 |
| API / Swagger | http://localhost:8000/docs |
| Health | http://localhost:8000/health |
| PostgreSQL | `localhost:5432` (`flight` / `flight` / `flight`) |
| Redis | `localhost:6379` |

Datos demo: un vuelo diario/semanal en **5 rutas en ambos sentidos** (BOG↔MDE, BOG↔CLO, BOG↔CTG,
BOG↔MIA, MDE↔CTG) **desde hoy hasta el 28 de febrero de 2027** (≈950 vuelos), con precios y
layouts variados (30×ABCDEF y 20×ABCD). La carga es **incremental**: re-ejecutarla no duplica y
completa los días que falten. Para recargarlos: `make seed`.

### Opción B — desarrollo sin Docker

Necesitas PostgreSQL y Redis locales (o `python scripts/setup.py --only services` para levantarlos con Docker).

```bash
python scripts/setup.py          # .env, venv de backend, deps de npm, servicios, migración y seed
make dev-api                     # API con recarga en :8000
make dev-web                     # Vite en :5173 (en otra terminal)
```

### Pruebas (no requieren Docker)

```bash
python tests/run_all.py          # lint + API + web + build  (gate completo)
python tests/run_all.py --only api
python tests/run_all.py --only web
make load                        # prueba de carga con Locust (requiere el stack arriba)
```

Las pruebas de backend usan **SQLite en memoria + fakeredis**, por eso no necesitan Docker.
El último resultado completo: **lint OK · 146 pruebas de API con 96 % de cobertura · 35 pruebas web · build OK**.

---

## Cómo probar el tiempo real con dos pestañas

1. Abre http://localhost:5173 en **dos pestañas** (idealmente una en ventana normal y otra en incógnito,
   o dos navegadores, para tener dos `sessionStorage` distintos).
2. En la pestaña A: busca un vuelo, entra a **Elegir asiento** y haz clic en un asiento disponible.
   Aparece como **tu selección** (azul, ✓) con temporizador.
3. En la pestaña B (mismo vuelo): el asiento aparece **bloqueado** (amarillo, ◷) **al instante**.
4. Prueba a comprar en A: la pestaña B lo verá **ocupado** (gris, ✕) en cuanto se confirme.
5. Abre `http://localhost:5173/dashboard/<id-del-vuelo>` en una tercera pestaña: los contadores
   (disponibles / bloqueados / reservados) se actualizan en vivo con cada acción.
6. Espera a que expire el bloqueo (7 min, o pon `LOCK_TTL_SECONDS=20` en `.env` y reinicia): el asiento
   vuelve a **disponible** en todas las pestañas.

> El indicador en la cabecera muestra el estado de la conexión WebSocket (verde = en vivo,
> ámbar = reconectando). Al reconectar, el cliente pide un snapshot nuevo y se resincroniza.

### Cambiar el estado de un vuelo (demo administrador)

```bash
curl -X PATCH http://localhost:8000/api/admin/flights/<id>/status \
     -H "Content-Type: application/json" -d '{"status":"DELAYED"}'
```

El badge del vuelo cambia en todas las listas abiertas sin recargar.

---

## Estructura del repositorio

```
backend/app/      domain · application · infrastructure · api   (FastAPI, hexagonal)
frontend/src/     features/flights · seats · booking · dashboard, components, lib, styles
tests/            TODO el código de pruebas (backend: pytest, frontend: vitest) + run_all.py
shared/           Types TypeScript generados desde OpenAPI (`make types`)
docs/             architecture · ia · scaling · sustentacion
.agents/          Guía para agentes de IA: triggers, skills, patrones, design system
```

## Decisiones de producto clave

- **Sin autenticación** (fuera de alcance): el cliente genera un UUID en `sessionStorage` y lo envía
  como `X-Session-Id`.
- **Bloqueo temporal de 7 min**, máximo **4 asientos** por sesión. Hacer clic en tu propio asiento lo libera.
- **Pago simulado**: se aprueba cualquier tarjeta de 16 dígitos con vencimiento futuro y CVV de 3 dígitos;
  la tarjeta `4000 0000 0000 0002` simula un **rechazo**.
- Precios en **COP** (enteros), formateados con `Intl.NumberFormat("es-CO")`.
