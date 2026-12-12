import { useQuery } from "@tanstack/react-query";
import { api, type OccupancyDto } from "@/lib/api";

export const occupancyQueryKey = (flightId: string) => ["occupancy", flightId];

export function useOccupancy(flightId: string) {
  return useQuery<OccupancyDto>({
    queryKey: occupancyQueryKey(flightId),
    queryFn: () => api.getOccupancy(flightId),
    enabled: Boolean(flightId),
  });
}
