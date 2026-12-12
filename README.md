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
Último gate completo: **lint OK · 303 pruebas de API (94,10 % de cobertura) · 69 pruebas web · build OK**.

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

## Panel de administración (pruebas)

El panel permite probar cambios de estado, asientos y simulación de demanda en tiempo real; no está enlazado
desde la navegación pública. Es una herramienta de desarrollo, no un sistema de autenticación para producción.
En `.env.example` viene habilitado para desarrollo con `ADMIN_ENABLED=true` y `ADMIN_TOKEN=admin-dev-token`.
La API admin exige `X-Admin-Token`; el cliente guarda el token en `sessionStorage` hasta cerrar la pestaña.
Para deshabilitarlo en un despliegue, configura `ADMIN_ENABLED=false`.

### Prueba manual con dos pestañas

1. **Pestaña A:** abre http://localhost:5173/ y busca una ruta para dejar visible la lista de vuelos.
2. **Pestaña B:** abre http://localhost:5173/admin e introduce el valor de `ADMIN_TOKEN` (por defecto,
   `admin-dev-token` en desarrollo).
3. En B, cambia un vuelo a `CANCELLED`: comprueba que A muestra el nuevo estado sin recargar. Cambia a
   `DELAYED` con 45 minutos y verifica el indicador `+45 min`; vuelve a `SCHEDULED`.
4. Con el mapa del vuelo abierto en otra pestaña, vuelve a cambiarlo a `CANCELLED`: aparece el aviso de
   cancelación, se ocultan el mapa y las acciones de reserva, y **Volver a ver vuelos** regresa al inicio.
5. En B, abre **Gestionar asientos**. Usa **Llenar 10 aleatorios** y **Bloquear 10**; la ocupación y el
   registro de eventos deben actualizarse en vivo. Los bloqueos de esta acción expiran automáticamente.
6. Usa **Llenar todo** y comprueba que el vuelo pasa a `SOLD_OUT`; luego **Reiniciar vuelo** y confirma
   que se liberan los asientos y el estado vuelve a `SCHEDULED`.
7. Inicia la simulación en modo `mixed` con intervalo de 500 ms y observa la ocupación y el registro en
   B. Para comprobar el mapa desde otro cliente, abre opcionalmente una tercera pestaña en
   `/flights/<id-del-vuelo>`.

**Precaución:** reiniciar un vuelo elimina sus reservas de prueba y bloqueos. No habilites este panel en
producción; las simulaciones son locales al proceso de API y no se coordinan entre réplicas.

## Estado automático "Ya salió" (Fase 8)

La hora efectiva de salida es `departure_at + delay_minutes`, almacenada y comparada como un instante
UTC consciente de zona horaria; las fechas visibles y el día de búsqueda usan `America/Bogota` (GMT-5).
Al llegar ese instante, el vuelo pasa a `DEPARTED` ("Ya salió"), desaparecen sus bloqueos temporales y
se emiten eventos para actualizar la lista y los mapas abiertos. Los vuelos cancelados no cambian de
estado. La API sigue rechazando bloqueos y confirmaciones aunque una pestaña aún muestre datos antiguos.

### Prueba manual con los vuelos DEMO-SOON

1. Ejecuta `make seed`; se crean/actualizan los vuelos `DEMO-SOON-2` y `DEMO-SOON-5`, con salida
   aproximadamente en 2 y 5 minutos según la hora de Bogotá.
2. En la pestaña A busca BOG→MDE para hoy. En la pestaña B abre el mapa de uno de esos vuelos y bloquea
   un asiento.
3. Espera la salida: A debe mostrar "Ya salió" y deshabilitar "Elegir asiento" sin recargar; B debe
   mostrar el aviso de solo lectura, deshabilitar los asientos y perder el bloqueo. Si se intenta pagar
   con un estado de checkout que ya estaba abierto, la API responde `409 FLIGHT_DEPARTED`.
4. Un vuelo cuya salida de hoy ya pasó aparece como "Ya salió" desde el inicio. Un vuelo `CANCELLED`
   permanece cancelado.
5. Para repetir la prueba sin esperar, abre `/admin`, introduce el `ADMIN_TOKEN` y usa **Salir en 1 min**
   en la fila del vuelo. Este reschedule de prueba es la única operación admin que reactiva un vuelo
   `DEPARTED`.

---

## Validaciones del pago

El formulario de checkout sanitiza y valida los datos mientras se escriben y al salir de cada campo.
La API aplica las mismas reglas y responde con `422 VALIDATION_ERROR` y errores asociados a cada campo.
El número de tarjeta se envía como `payment.card_number`, solo con dígitos; la tarjeta ficticia se usa
únicamente para la simulación: no se almacena ni se registra en logs. No se aplica validación Luhn.

### Prueba manual

1. Busca un vuelo, elige un asiento y abre el checkout.
2. Escribe `Juan2 Pérez!` en el nombre: se muestra `Juan Pérez`. Un nombre de una sola letra muestra
   "Usa solo letras (mínimo 2).".
3. Escribe `juan@correo` en el correo y sal del campo: se muestra el error de correo válido.
4. Escribe `4242abcd424242424242424242` en la tarjeta: se muestra `4242 4242 4242 4242`.
   Puedes editar dígitos en medio o borrar junto a un espacio sin perder la posición del cursor.
5. Escribe `5` en vencimiento: se muestra `05/`. Pegar `12/2030` o `122030` produce `12/30`;
   los meses se comparan con la fecha actual de Bogotá.
6. Escribe `12ab3456` en CVV: se muestra enmascarado como `1234`.
7. Con los demás campos válidos, usa `4000 0000 0000 0002`: el checkout conserva el rechazo simulado
   con `402 PAYMENT_DECLINED`. Una tarjeta aprobada de prueba continúa al tiquete; `409 SEAT_BOOKED`
   y `410 LOCK_EXPIRED` vuelven al mapa, mientras que `409 FLIGHT_DEPARTED` vuelve al buscador.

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

- La API pública no requiere autenticación: el cliente genera un UUID en `sessionStorage` y lo envía como
  `X-Session-Id`. El panel de pruebas es la excepción: solo sus endpoints exigen `X-Admin-Token`; no
  sustituye autenticación de producción y debe deshabilitarse con `ADMIN_ENABLED=false`.
- **Bloqueo temporal de 7 min**, máximo **4 asientos** por sesión. Hacer clic en tu propio asiento lo libera.
- **Pago simulado**: se aprueba cualquier tarjeta de 16 dígitos con vencimiento futuro y CVV de 3 dígitos;
  la tarjeta `4000 0000 0000 0002` simula un **rechazo**.
- Precios en **COP** (enteros), formateados con `Intl.NumberFormat("es-CO")`.
