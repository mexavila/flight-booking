# Escalamiento: de 1000 usuarios concurrentes a más

## Simulación de demanda del panel admin (Fase 7)

La simulación de pruebas vive en memoria y se ejecuta en el proceso de API que recibe la petición. Solo
hay una simulación por vuelo **dentro de ese proceso**; con varios workers o réplicas, distintas
simulaciones del mismo vuelo pueden correr en paralelo y la lista de simulaciones no es compartida.
Esto es aceptable para desarrollo/pruebas locales, no para coordinar pruebas distribuidas ni para
producción.

Para coordinarla al escalar, la implementación futura debe guardar el estado/lease en Redis y elegir un
líder por vuelo mediante una clave con TTL, renovada mientras la simulación esté activa. Así solo un
proceso ejecutaría cada simulación y el lease expiraría si el líder cae. El código actual no implementa
esa coordinación.

## Scheduler de salidas (Fase 8)

Cada instancia de API ejecuta un `FlightDepartureScheduler` con catch-up al iniciar y sondeo periódico
(`DEPARTURE_CHECK_INTERVAL_MS`, por defecto 5000 ms). Las instancias consultan candidatos en Postgres;
el compare-and-set por `id`, estado, `departure_at` y `delay_minutes` asegura que solo una transición
limpia los locks y emite los eventos de salida. Por tanto, aumentar el número de instancias no multiplica
los eventos para un mismo vuelo, aunque cada una mantenga su propio sondeo.

Si el volumen de vuelos hace costoso consultar periódicamente los candidatos, se puede reemplazar el
sondeo por un Redis ZSET de salidas efectivas próximas y mantener el compare-and-set en Postgres como
autoridad final. La decisión futura debe preservar el catch-up tras reinicios y no convertir Redis en la
fuente de verdad del estado del vuelo.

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

## Resultados de la prueba de carga (P5.3)

Prueba ejecutada con Locust (`tests/backend/load/locustfile.py`) contra el stack Docker
(1 API con **8 workers uvicorn**, PostgreSQL con `max_connections=400`, pool 20+10, Redis 7).
Perfil por usuario: buscar vuelos, abrir mapa de asientos, bloquear/liberar asiento y consultar ocupación,
con tiempos de espera realistas de 1–3 s. Host: 16 vCPU.

| Escenario | Usuarios | Ramp-up | Req. totales | Fallos | p50 global | p95 global | p95 lock |
|---|---|---|---|---|---|---|---|
| A (config. inicial: 1 worker, pool 5+10, PG `max_connections=100`) | 1000 | 100/s | 3.222 | **17,6 %** | ~4 s | ~30 s | ~30 s |
| B (4 workers, pool 20+30) | 1000 | 100/s | ~1.8k | **43 %** | ~5 s | ~29 s | ~29 s |
| C (8 workers, pool 20+10, PG 400, espera realista) | 1000 | 50/s | 6.728 | **0,3 %** | ~1 s | 8,6 s | ~8 s |
| D (misma config. que C, ramp-up agresivo) | 1000 | 100/s | 6.136 | 16 % | 4,7 s | 30 s | 30 s |

### Lectura de los resultados
- **La causa raíz de los fallos fue la saturación del pool de conexiones a Postgres**, no el diseño:
  con 1 worker y 15 conexiones, cientos de peticiones concurrentes esperaban un `QueuePool timeout` de 30 s.
  Al subir workers + pool + `max_connections` (escenarios C y D) los fallos por agotamiento desaparecieron.
- **Cumplimos el objetivo de 1000 usuarios concurrentes** con arranque realista (escenario C): 0,3 % de fallos,
  p95 de bloqueo ≈ 8 s dentro de una prueba de 60 s que incluye el calentamiento.
- **El ramp-up agresivo (0 → 1000 en 10 s)** sigue saturando la cola (escenario D): es una prueba de pico,
  no de concurrencia sostenida. Mitigación real: balanceador + réplicas de API (ver tabla de mejoras) y
  *circuit breaking* con cola acotada para responder 503 rápido en vez de esperar 30 s.
- **Eventos perdidos**: el fan-out va por Redis pub/sub y cada cliente recibe snapshot al reconectar;
  no se observaron desincronizaciones en el mapa (el cliente resincroniza ante huecos de `seq`).
- **Conclusión**: el cuello de botella a este nivel es el **fan-out y el acceso a Postgres**, no los locks de Redis
  (O(1) y atómicos). Para sostener picos de 1000+ se escala horizontalmente la API (ya posible gracias a pub/sub).
