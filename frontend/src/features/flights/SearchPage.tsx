import { useEffect } from "react";
import { SearchForm } from "@/features/flights/SearchForm";
import { FlightList } from "@/features/flights/FlightList";
import { useFlights } from "@/features/flights/useFlights";
import { useFlightsLive } from "@/features/flights/useFlightsLive";
import { defaultSearchParams } from "@/features/flights/searchDefaults";
import { useConnection } from "@/lib/connection";
import type { SearchParams } from "@/lib/api";
import { useState } from "react";
import { Button } from "@/components/Button";
import { api } from "@/lib/api";
import { useQuery } from "@tanstack/react-query";

export function SearchPage() {
  const [params, setParams] = useState<SearchParams>(() => defaultSearchParams());
  const [showHistory, setShowHistory] = useState(false);
  const [historyPage, setHistoryPage] = useState(1);
  const query = useFlights(params);
  const history = useQuery({
    queryKey: ["flight-history", params, historyPage],
    queryFn: () => api.historyFlights(params, historyPage),
    enabled: showHistory,
  });
  const { status } = useFlightsLive(params);
  const { setStatus } = useConnection();

  useEffect(() => {
    setStatus(status);
  }, [status, setStatus]);

  const activeFlights = showHistory ? history.data?.items : query.data;
  const isLoading = showHistory ? history.isLoading : query.isLoading;
  const isError = showHistory ? history.isError : query.isError;

  return (
    <main className="mx-auto flex max-w-6xl flex-col gap-6 p-4 md:p-8">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-xl font-semibold text-brand-900">
          {showHistory ? "Vuelos antiguos" : "Buscar vuelos"}
        </h1>
        <Button
          type="button"
          variant="secondary"
          onClick={() => {
            setShowHistory((visible) => !visible);
            setHistoryPage(1);
          }}
        >
          {showHistory ? "Volver a vuelos disponibles" : "Ver vuelos antiguos"}
        </Button>
      </div>
      <SearchForm onSearch={(next) => { setParams(next); setHistoryPage(1); }} />
      <FlightList
        flights={activeFlights}
        isLoading={isLoading}
        isError={isError}
        onRetry={() => void (showHistory ? history.refetch() : query.refetch())}
      />
      {showHistory && history.data && history.data.total_pages > 0 ? (
        <nav className="flex items-center justify-center gap-3" aria-label="Paginación de vuelos antiguos">
          <Button size="sm" variant="ghost" disabled={historyPage <= 1} onClick={() => setHistoryPage((p) => p - 1)}>
            Anterior
          </Button>
          <span className="text-sm text-text-muted">Página {history.data.page} de {history.data.total_pages}</span>
          <Button size="sm" variant="ghost" disabled={historyPage >= history.data.total_pages} onClick={() => setHistoryPage((p) => p + 1)}>
            Siguiente
          </Button>
        </nav>
      ) : null}
    </main>
  );
}
