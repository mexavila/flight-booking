---
name: frontend-react
description: Use when creating or changing React code (pages, components, hooks, WebSocket client, seat map).
---
# Skill: frontend-react

## Layout (Vite default + feature folders)
```
frontend/src/
├── main.tsx  App.tsx  routes.tsx
├── features/
│   ├── flights/      # SearchForm, FlightList, useFlights, useFlightsLive
│   ├── seats/        # SeatMap, Seat, Legend, useSeatMap, useSeatActions
│   ├── booking/      # CheckoutForm, TicketView, useBooking
│   └── dashboard/    # OccupancyDashboard, useOccupancy
├── components/       # ui primitives: Button, Card, Badge, Input, Spinner, Toast
├── lib/              # api client (fetch), ws client, session id, formatters
└── styles/           # index.css (tailwind + CSS variables from design-system.md)
```

## Rules
- TypeScript strict. Import API/event types from `shared/` (generated). Never hand-write duplicate DTOs.
- **Server state = TanStack Query.** WS events patch the query cache (`queryClient.setQueryData`); do not duplicate in local state.
- One reusable `useWebSocket(url, onEvent)` hook: exponential backoff reconnect, heartbeat ping, **refetch snapshot on reconnect or `seq` gap**.
- Session id: `crypto.randomUUID()` stored in `sessionStorage`, sent as `X-Session-Id`.
- Components: small, presentational; logic in hooks. Props typed; no `any`.
- Styling: Tailwind classes mapped to tokens in `.agents/design/design-system.md`. No inline hex colors.
- Accessibility: seats are `<button>` with `aria-label="Asiento 12A, disponible"`, visible focus, state shown by color **and** icon/pattern.
- Show countdown for the user's own lock; on expiry show toast and clear selection.
- Optimistic UI only for the user's own click; roll back on 409.

## Tests (vitest + RTL) — in `/tests/frontend/{components,hooks,features}`, never next to the component
Import app code with the `@/` alias. Run via skill `run-tests`.
- Render states of `Seat` (available / locked / mine / booked / disabled).
- `useWebSocket` with a mocked `WebSocket`: event → cache update, reconnect → refetch.
- `SeatMap`: clicking calls lock endpoint; a `seat.locked` event disables the seat.

## Troubleshooting
- Duplicate WS connections in dev → React StrictMode double-mount; clean up in `useEffect` return.
