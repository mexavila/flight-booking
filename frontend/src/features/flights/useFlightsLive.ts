import { useQueryClient } from "@tanstack/react-query";
import { useWebSocket } from "@/lib/useWebSocket";
import { wsFlightsUrl, type RealtimeEvent } from "@/lib/ws";
import type { Flight, SearchParams } from "@/lib/api";

export const flightsQueryKey = (params: SearchParams) => ["flights", params];

const STATUSES = ["SCHEDULED", "DELAYED", "CANCELLED", "SOLD_OUT", "DEPARTED"] as const;

function isStatus(value: unknown): value is Flight["status"] {
  return typeof value === "string" && (STATUSES as readonly string[]).includes(value);
}

/** Fields that `flight.updated` may change on a cached flight row. */
function patchFlight(flight: Flight, payload: Record<string, unknown>): Flight {
  const next: Flight = { ...flight };
  if (isStatus(payload.status)) next.status = payload.status;
  if (typeof payload.delay_minutes === "number") next.delay_minutes = payload.delay_minutes;
  if (typeof payload.departure_at === "string") next.departure_at = payload.departure_at;
  if (typeof payload.price === "number") next.price = payload.price;
  return next;
}

/**
 * Patches the flight list caches on `flight.updated` (status, delay, effective departure)
 * so an admin change shows up in every open list without a reload (US1).
 */
export function useFlightsLive(params: SearchParams) {
  const queryClient = useQueryClient();

  const handle = (event: RealtimeEvent) => {
    if (event.type !== "flight.updated") return;
    const payload = event.payload;
    const id = typeof payload.id === "string" ? payload.id : event.flight_id;
    const apply = (old: Flight[] | undefined) =>
      old ? old.map((f) => (f.id === id ? patchFlight(f, payload) : f)) : old;
    queryClient.setQueriesData<Flight[]>({ queryKey: ["flights"] }, apply);
    queryClient.setQueryData<Flight[]>(flightsQueryKey(params), apply);
    // A single-flight detail cache (seat map header) also follows the change.
    queryClient.setQueryData<Flight>(["flight", id], (old) =>
      old ? patchFlight(old, payload) : old,
    );
  };

  return useWebSocket(wsFlightsUrl(), handle);
}
