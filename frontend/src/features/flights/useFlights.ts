import { useQuery } from "@tanstack/react-query";
import { api, type SearchParams } from "@/lib/api";

export function useFlights(params: SearchParams) {
  return useQuery({
    queryKey: ["flights", params],
    queryFn: () => api.searchFlights(params),
  });
}
