# Escalamiento: de 1000 usuarios concurrentes a más

## Línea base (1000 usuarios concurrentes)
- 1000 WebSockets ≈ memoria baja (decenas de KB por conexión) → una máquina de 2–4 vCPU basta.
- 2–4 workers `uvicorn` + 1 PostgreSQL + 1 Redis. Los locks viven en Redis (O(1)); Postgres solo recibe búsquedas y confirmaciones.
- Ya es horizontalmente escalable en la API: el fan-out pasa por Redis pub/sub, no por memoria local.

## Cuellos de botella esperados y mejoras (por orden de impacto)
| Etapa | Usuarios aprox. | Mejora |
|---|---|---|
| 1 | 1k → 5k | Réplicas de API detrás de un balanceador (WS con timeouts largos, sin sticky gracias a pub/sub). Subir `ulimit -n`, pool de conexiones PG ajustado. |
| 2 | 5k → 20k | Separar un **gateway de tiempo real** (servicio WS) de la API REST; escalar cada uno por separado. Cachear búsquedas de vuelos (Redis/CDN, TTL corto + invalidación por evento). |
| 3 | 20k → 100k | **Coalescing/batching** de eventos (p. ej. ocupación cada 250 ms), mapas de asientos como snapshot comprimido + deltas binarios. Suscripción por vuelo (solo recibe quien mira ese vuelo). Rate limiting por sesión/IP. |
| 4 | 100k+ | Redis Cluster (shard por `flight_id`), **Redis Streams / NATS / Kafka** en lugar de pub/sub (entrega y replay), PostgreSQL con réplicas de lectura y particionado de `bookings` por fecha de vuelo, patrón **outbox** para consistencia DB→eventos. |

## Otras mejoras
- Kubernetes + HPA por conexiones WS activas y CPU; despliegues sin cortes (drain de WS).
- Observabilidad: métricas Prometheus (locks/s, latencia de lock, conexiones WS, eventos/s), trazas OpenTelemetry, alertas.
- Resiliencia: idempotency keys en `POST /bookings`, reintentos con backoff, circuit breaker en el gateway de pago real, degradación a polling/SSE si falla WS.
- Seguridad: autenticación (JWT), límites por usuario, protección anti-bots sobre bloqueo de asientos (evitar acaparamiento).
- Multi-región: vuelos asignados a una región "dueña" del inventario para evitar conflictos de escritura.
- Cuando el equipo/dominio crezca: extraer `bookings` y `realtime` como servicios (los puertos hexagonales ya marcan el corte).

## Cómo validar
`make load` (locust, 1000 usuarios) · registrar p95 de lock/confirm y eventos perdidos · documentar resultados aquí.
