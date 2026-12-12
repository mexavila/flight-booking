# Uso de Inteligencia Artificial

Este documento describe cómo se usó IA para construir el proyecto, con criterio propio: qué se aceptó,
qué se corrigió y qué aportó valor real.

## 1. Herramientas y modelos

| Herramienta | Rol |
|---|---|
| **Codex (agente CLI, GPT-5-class)** | Ejecución autónoma de todas las fases de `GUIA.md`: scaffolding, backend, frontend, pruebas, docs. |
| **Copilot SDK en VS Code (modelo/versión no expuestos en esta sesión)** | Reanudación de P7.11: revisión del estado, actualización documental y gate completo. |
| **Vitest + React Testing Library** | Generación de pruebas de componentes y hooks (verificación de la salida de IA). |
| **pytest + httpx + fakeredis + locust** | Pruebas de API, WebSocket, concurrencia y carga. |

La IA trabajó en **modo autónomo por fases**, con un **gate de pruebas obligatorio** (`python tests/run_all.py`)
antes de cada commit y de cada merge: la IA no podía avanzar con pruebas en rojo.

## 2. Prompts clave (tomados de `.agents/ai-log.md`)

- **Arranque autónomo total**: *"Ejecuta todos los pasos pendientes de todas las fases de GUIA.md en orden:
  análisis breve → rama feature → tests primero en /tests → código → run-tests hasta ALL GREEN → marcar en
  GUIA.md → commit. Gate obligatorio; no avanzar con rojo."*
- **Reanudación**: *"Sigue GUIA.md §0: lee AGENTS.md y GUIA.md, verifica git y ejecuta las pruebas, concilia
  el CURRENT POINTER con la realidad y continúa desde el primer paso pendiente."*
- **Bloqueos de tests**: *"Si algo falla, diagnostica la causa raíz, corrige y repite TODO. Prohibido saltar
  tests, debilitar asserts o bajar la cobertura."*
- **Panel admin**: *"Lee AGENTS.md, GUIA.md y la especificación de Fase 7; adapta la documentación al código
  y verifica el gate completo."*
- **Estado "Ya salió"**: *"Implementa la Fase 8: estado DEPARTED automático según la hora de Bogotá,
  bloqueo server-side, actualización en vivo y prueba repetible desde el panel admin."*

## 3. Casos donde la IA erró y cómo se corrigió (criterio propio)

Estos son fallos reales que la IA introdujo y que se detectaron **por las pruebas**, no por revisión manual.
En cada caso se corrigió la **causa raíz**, nunca el test.

| Fase | Error de la IA | Detección | Corrección |
|---|---|---|---|
| 0 | `npm install` dejó paquetes divididos entre raíz y `frontend/node_modules` (`jsdom` anidado, falta `.bin` de eslint); además `run_all.py` reventaba con Unicode en consola cp1252. | `run_all.py` en rojo (web/lint). | `jsdom` como devDependency raíz; eslint con `--no-eslintrc -c .eslintrc.cjs --resolve-plugins-relative-to .`; `reconfigure(encoding="utf-8")` en el runner. |
| 1 | La prueba de WebSocket se **colgaba**: publicar desde un hilo del test a fakeredis producía interbloqueo, y el hub se construía antes de que el lifespan lo reemplazara. | Test colgado (timeout). | Fábrica de pub/sub **inyectable** (puerto), inyectar `app.state.ws_manager` **después** de arrancar el `TestClient`, y un helper *poll-until-subscribed*. |
| 2 | El mapa de asientos **no se re-renderizaba** con eventos WS: renderizaba desde una prop mientras el hook parcheaba la caché de Query. | Prueba de `SeatMap` en rojo (asiento no se deshabilitaba). | `SeatMap` lee de la **caché de TanStack Query** (`useSeatMap`), así los parches de la caché re-renderizan. |
| 3 | Prueba de expiración **inestable** (`ttl_ms=20` vencía antes del `assert_owned`). | Fallo intermitente. | *Poll* del TTL de Redis hasta que la clave desaparece (sin `sleep` fijo) antes de afirmar `LockExpired`. |
| 4 | Prueba de *coalescing* de ocupación devolvía 0 mensajes y el bucle re-bloqueaba el mismo asiento. | `pytest` en rojo. | Colector con `listen()` en segundo plano, asientos distintos por ráfaga, y afirmar "≤5 mensajes + estado final correcto". |
| 5 | La prueba de carga de 1000 usuarios dio **43 % de fallos**: `QueuePool limit … overflow`. La IA subió workers sin revisar el límite de conexiones de Postgres. | Locust: `locust_failures.csv` + logs del contenedor. | `max_connections=400`, 8 workers, pool 20+10, tiempos de espera realistas → **0,3 % de fallos**. La causa era **configuración de capacidad**, no el diseño. |

| 8 | La primera regresión de salida intentó leer dos snapshots iniciales del mismo WebSocket y se quedó esperando. | La prueba focalizada quedó bloqueada en el segundo `receive_json`; el stack trace señaló la lectura duplicada. | Guardar el primer snapshot y comprobar su payload antes de publicar la transición; el caso integrado pasó sin cambiar el comportamiento de producto. |

## 4. Impacto: tiempo ahorrado y áreas de mayor valor

| Área | Aporte de la IA | Valor |
|---|---|---|
| Scaffolding y cableado (Fases 0–1) | Estructura hexagonal, configuración de pruebas, migraciones, seed. | Alto: elimina trabajo repetitivo y errores de configuración. |
| Concurrencia (Fase 2–3) | Scripts Lua, suite de contrato de lock store, pruebas de carrera. | **Muy alto**: el reto central del enunciado. |
| Frontend en tiempo real (Fases 2–4) | Hook de WebSocket con backoff, parcheo de caché, resincronización por `seq`. | Alto: UX en vivo sin recargar. |
| Panel de pruebas (Fase 7) | Herramientas admin para cambiar vuelos/asientos, simular demanda y observar eventos. | Alto: permite ejercitar la sincronización en vivo sin esperar usuarios reales. |
| Estado automático (Fase 8) | Regla horaria, compare-and-set, protección de reservas y transición observable desde dos clientes. | Alto: automatiza el límite de reserva y facilita repetir la prueba desde el panel. |
| Documentación (Fase 6) | README, arquitectura, escala y sustentación a partir del código real. | Alto: coherencia entre lo documentado y lo implementado. |

**Tiempo estimado ahorrado**: ~30 h de trabajo manual (scaffolding + pruebas + wiring + docs).

**Dónde la IA aportó menos valor y exigió más criterio**: el **dimensionamiento bajo carga** (Fase 5). La IA
propuso subir workers, pero la causa raíz era el pool de conexiones y `max_connections` de Postgres; fue
necesario leer los logs del contenedor y los CSV de Locust para diagnosticarlo. Lección: la IA acelera el
código, pero las decisiones de capacidad y rendimiento requieren medición y juicio humano.

## 5. Metodología de verificación

Cada contribución de la IA se aceptó solo si:

1. Las **pruebas nuevas** (en `/tests`) pasaban y cubrían el comportamiento (cobertura de API ≥ 80 %, real ~96 %).
2. El **gate completo** (`lint + api + web + build`) quedaba **ALL GREEN**.
3. La lógica de concurrencia tenía una **prueba dedicada** (50 locks concurrentes, doble confirmación, expiración).
4. La documentación coincidía con el código (sin afirmaciones de marketing).
