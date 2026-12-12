# Guion de sustentación (30 minutos)

## 1. Pitch de 2 minutos

> "Construimos un prototipo de reserva de vuelos en tiempo real. El problema difícil no es listar vuelos:
> es que **miles de usuarios compitan por el mismo asiento** sin que dos lo reserven, y que **todos vean los
> cambios al instante**. Resolvimos eso combinando **Redis con scripts Lua atómicos** para los bloqueos
> temporales, **WebSockets con snapshot + deltas** para la sincronización, y una **restricción única en
> PostgreSQL** como última línea de defensa. El resultado: el asiento se bloquea por 7 minutos para que el
> usuario pague, se libera solo si no compra, y cualquier doble reserva es **imposible por diseño**. Todo
> está cubierto por pruebas automatizadas, incluida una batería de concurrencia que lanza 50 intentos
> simultáneos sobre un asiento y verifica que solo uno gana."

## 2. Orden del recorrido de la arquitectura (≈10 min)

1. **Diagrama general** (`docs/architecture.md`): SPA React ↔ API FastAPI ↔ Redis ↔ PostgreSQL.
2. **Capas hexagonales**: `domain` (puertos) → `application` (casos de uso) → `infrastructure` (adaptadores) →
   `api` (routers). Mostrar que `api/deps.py` es el único lugar de cableado.
3. **Estado del asiento** = lock (Redis) ∪ reservado (Postgres). Abrir `app/domain/seats.py` y
   `app/infrastructure/redis_lock_store.py`.
4. **El flujo de bloqueo y compra** (`application/lock_seat.py` + `application/confirm_booking.py`): zoom en la
   verificación de propiedad y en la transacción de inserción.
5. **La garantía dura**: `UNIQUE(flight_id, seat_number)` en la migración `0001_initial.py`.
6. **Tiempo real**: `api/ws.py` + `api/ws_hub.py` — snapshot al conectar, deltas por pub/sub, `seq`, resync.
7. **Pruebas**: abrir `tests/backend/concurrency/` y mostrar los 6 casos obligatorios.
8. **Carga**: `docs/scaling.md` — resultados y cuello de botella real (pool de Postgres).

## 3. Guion de demo con dos pestañas (≈10 min)

| Paso | Acción | Debe observarse |
|---|---|---|
| 1 | Abrir `http://localhost:5173` en pestaña A y en B (una en incógnito). | Dos sesiones distintas (UUID en `sessionStorage`). |
| 2 | Buscar BOG → MDE y entrar a **Elegir asiento** en ambas. | Mapa de 180 asientos, leyenda, indicador **En vivo** verde. |
| 3 | En A, clic en `12A`. | A: azul ✓ con temporizador. B: **amarillo ◷ al instante**. |
| 4 | En B, clic en `12A`. | Error 409 → toast en español "bloqueado por otra persona". |
| 5 | En A, "Continuar al pago", llenar datos, confirmar. | Ticket con código `FB-XXXXXX`. B: asiento **gris ✕**. |
| 6 | Abrir `/dashboard/<id>` en una tercera pestaña. | Contadores se actualizan en vivo (bloqueados, reservados). |
| 7 | (Opcional) `LOCK_TTL_SECONDS=20` y bloquear sin comprar. | Tras 20 s el asiento vuelve a **disponible** en todas las pestañas. |
| 8 | (Opcional) `PATCH /api/admin/flights/<id>/status {"status":"DELAYED"}`. | El badge cambia sin recargar en la lista. |

**Respaldo si la demo en vivo falla**: mostrar las pruebas automáticas equivalentes
(`test_two_clients_receive_seat_locked`, `test_burst_of_events_coalesces_into_one_message`,
`useFlightsLive patches the cache`) y los resultados de `python tests/run_all.py`.

## 4. Diez preguntas probables y sus respuestas

1. **¿Por qué los locks van en Redis y no en Postgres?**
   Los locks son efímeros (TTL), de altísima frecuencia y O(1). Redis con `SET NX PX` + Lua resuelve la
   carrera atómicamente sin tocar disco. Postgres se reserva para la verdad final (reservas), donde una
   restricción única da la garantía dura.

2. **¿Por qué no usar solo Postgres, p. ej. `SELECT … FOR UPDATE`?**
   Se podría, pero cada intento de bloqueo (incluido el abandono por expiración) generaría filas, escrituras y
   contención en la misma tabla. Con 1000 usuarios mirando mapas, eso es insostenible. Además el TTL nativo de
   Redis evita un job de limpieza pesado.

3. **¿Qué pasa si Redis se cae?**
   Los locks se pierden (son temporales por diseño): el usuario reintenta bloquear. El set de asientos
   **reservados se reconstruye desde Postgres al arrancar** (`BookedSetRebuilder`), y el sweeper limpia locks
   fantasma. **Las reservas nunca se pierden** porque viven en Postgres.

4. **¿Qué pasa si Postgres se cae?**
   La verificación de lock sigue, pero la compra falla con error 500 controlado; el usuario puede reintentar.
   El lock sigue vigente hasta su TTL. Es el trade-off de tener la verdad en la DB: preferimos no confirmar
   nada antes que confirmar algo que no persistió.

5. **¿Cómo se escala a más de 1000 usuarios?**
   La API es **stateless**: el fan-out va por Redis pub/sub, así que se añaden réplicas tras un balanceador
   (sin sticky sessions). Detalle por etapas en `docs/scaling.md` (réplicas → gateway de tiempo real separado
   → coalescing/suscripción por vuelo → Redis Cluster/Streams).

6. **¿Por qué WebSockets y no SSE o polling?**
   Necesitamos **bidireccional** (ping/pong, futuros comandos) y baja latencia en ambos sentidos. SSE sería
   solo servidor→cliente y polling multiplicaría las peticiones. Los WebSockets nativos de FastAPI + pub/sub
   cubren ambos requisitos con poco código.

7. **¿Cómo garantizan que no haya doble reserva?**
   Tres capas: (1) Lua atómico para el lock, (2) verificación de propiedad antes de cobrar, (3) `UNIQUE(flight_id,
   seat_number)` en Postgres. Aunque dos transacciones pasaran (2), solo una inserta la fila; la otra recibe
   `SEAT_BOOKED 409`. Está probado en `tests/backend/concurrency/test_booking_race.py`.

8. **¿Qué pasa con el usuario que bloquea y no paga?**
   El TTL (7 min) libera el asiento. Un **sweeper** corre cada segundo, detecta locks vencidos y emite
   `seat.released {reason:"expired"}` para que todas las pestañas lo vean disponible al instante.

9. **¿Cómo se sincronizan los clientes si se desconectan?**
   Al conectar reciben un **snapshot** con el `seq` actual. Si el `seq` salta más de +1 o reconectan, descartan
   deltas y piden un snapshot nuevo. Así nunca divergen.

10. **¿Por qué un monolito modular y no microservicios?**
    Para un prototipo de un equipo y un día, un monolito desplegable es más simple de operar y de probar.
    Pero los **puertos hexagonales** marcan exactamente dónde cortar en `flights`, `seats`, `bookings` y
    `realtime` cuando el equipo o la carga lo justifiquen.

## 5. Cierre (30 s)

> "En resumen: el asiento se bloquea de forma atómica en Redis, se reserva de forma definitiva en Postgres con
> una garantía única, y todos los clientes se mantienen sincronizados con snapshot + deltas y resincronización
> por `seq`. Las pruebas de concurrencia y la de carga demuestran que el sistema **no permite doble reserva** y
> sostiene 1000 usuarios concurrentes. Gracias."
