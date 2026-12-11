# Sistema de reserva de vuelos en tiempo real

Prototipo de aerolínea: búsqueda de vuelos, mapa de asientos en vivo, bloqueo temporal de asiento
y confirmación de compra con pago simulado. Reto central: **evitar la doble reserva** y mantener
**sincronización instantánea** entre clientes vía WebSockets.

> Documentación pendiente (fase 6): `docs/architecture.md`, `docs/ia.md`, `docs/scaling.md`.

## Ejecución rápida

```bash
cp .env.example .env
docker compose up --build
```

- Web: http://localhost:5173
- API / Swagger: http://localhost:8000/docs
