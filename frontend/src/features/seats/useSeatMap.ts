import { useQuery } from "@tanstack/react-query";
import { api, getSessionId, type SeatMapDto } from "@/lib/api";

export const seatMapQueryKey = (flightId: string) => ["seatmap", flightId, getSessionId()];

export function useSeatMap(flightId: string) {
  return useQuery<SeatMapDto>({
    queryKey: seatMapQueryKey(flightId),
    queryFn: () => api.getSeats(flightId),
  });
}
