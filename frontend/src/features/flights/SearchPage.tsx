import { useEffect } from "react";
import { SearchForm } from "@/features/flights/SearchForm";
import { FlightList } from "@/features/flights/FlightList";
import { useFlights } from "@/features/flights/useFlights";
import { useFlightsLive } from "@/features/flights/useFlightsLive";
import { defaultSearchParams } from "@/features/flights/searchDefaults";
import { useConnection } from "@/lib/connection";
import type { SearchParams } from "@/lib/api";
import { useState } from "react";

export function SearchPage() {
  const [params, setParams] = useState<SearchParams>(() => defaultSearchParams());
  const query = useFlights(params);
  const { status } = useFlightsLive(params);
  const { setStatus } = useConnection();

  useEffect(() => {
    setStatus(status);
  }, [status, setStatus]);

  return (
    <main className="mx-auto flex max-w-6xl flex-col gap-6 p-4 md:p-8">
      <h1 className="text-xl font-semibold text-brand-900">Buscar vuelos</h1>
      <SearchForm onSearch={setParams} />
      <FlightList
        flights={query.data}
        isLoading={query.isLoading}
        isError={query.isError}
        onRetry={() => void query.refetch()}
      />
    </main>
  );
}
