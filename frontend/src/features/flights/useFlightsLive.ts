import { useQueryClient } from "@tanstack/react-query";
import { useWebSocket } from "@/lib/useWebSocket";
import { wsFlightsUrl, type RealtimeEvent } from "@/lib/ws";
import type { Flight, SearchParams } from "@/lib/api";

export const flightsQueryKey = (params: SearchParams) => ["flights", params];

/**
 * Patches the flight list caches when `flight.updated` arrives, so a status change
 * (admin PATCH) reflects in every open list without a reload.
 */
export function useFlightsLive(params: SearchParams) {
  const queryClient = useQueryClient();

  const handle = (event: RealtimeEvent) => {
    if (event.type !== "flight.updated") return;
    const payload = event.payload as Partial<Flight>;
    queryClient.setQueriesData<Flight[]>({ queryKey: ["flights"] }, (old) => {
      if (!old) return old;
      return old.map((f) =>
        f.id === payload.id ? { ...f, status: payload.status ?? f.status } : f,
      );
    });
    // Also keep the exact current search key fresh when it already exists.
    queryClient.setQueryData<Flight[]>(flightsQueryKey(params), (old) =>
      old
        ? old.map((f) => (f.id === payload.id ? { ...f, status: payload.status ?? f.status } : f))
        : old,
    );
  };

  return useWebSocket(wsFlightsUrl(), handle);
}
