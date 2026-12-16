import { useState } from "react";
import { Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { Badge } from "@/components/Badge";
import { Button } from "@/components/Button";
import { Skeleton } from "@/components/Skeleton";
import { useToast } from "@/components/Toast";
import { useFlights } from "@/features/flights/useFlights";
import { useFlightsLive } from "@/features/flights/useFlightsLive";
import { api } from "@/lib/api";
import { adminApi } from "@/lib/adminApi";
import { formatDate, formatTime } from "@/lib/format";
import type { Flight } from "@/lib/api";

const STATUSES: Flight["status"][] = ["SCHEDULED", "DELAYED", "CANCELLED", "SOLD_OUT", "DEPARTED"];

const TONE: Record<Flight["status"], "success" | "warning" | "danger" | "neutral"> = {
  SCHEDULED: "success",
  DELAYED: "warning",
  CANCELLED: "danger",
  SOLD_OUT: "neutral",
  DEPARTED: "neutral",
};

export function AdminFlightsPanel() {
  const { notify } = useToast();
  const [page, setPage] = useState(1);
  const [showHistory, setShowHistory] = useState(false);
  const activeParams = showHistory ? { includeDeparted: true } : {};
  const query = useFlights(activeParams);
  const history = useQuery({
    queryKey: ["admin-flight-history", page],
    queryFn: () => api.historyFlights({}, page),
    enabled: showHistory,
  });
  useFlightsLive(activeParams);
  const [busy, setBusy] = useState<string | null>(null);
  const [delays, setDelays] = useState<Record<string, string>>({});

  const changeStatus = async (flight: Flight, status: Flight["status"]) => {
    const minutes = Number(delays[flight.id] ?? "15");
    if (status === "DELAYED" && (!Number.isFinite(minutes) || minutes < 1)) {
      notify("Un vuelo retrasado necesita al menos 1 minuto.", "danger");
      return;
    }
    setBusy(flight.id);
    try {
      await adminApi.updateStatus(flight.id, status, status === "DELAYED" ? minutes : 0);
      notify("Estado actualizado. La lista se refresca por evento.", "success");
    } catch {
      notify("No se pudo actualizar el estado del vuelo.", "danger");
    } finally {
      setBusy(null);
    }
  };

  const reschedule = async (flight: Flight, minutesFromNow: number) => {
    setBusy(flight.id);
    try {
      await adminApi.reschedule(flight.id, minutesFromNow);
      notify("Salida reprogramada. La lista se actualiza por evento.", "success");
    } catch {
      notify("No se pudo reprogramar la salida del vuelo.", "danger");
    } finally {
      setBusy(null);
    }
  };

  const isLoading = showHistory ? history.isLoading : query.isLoading;
  const isError = showHistory ? history.isError : query.isError;
  if (isLoading) return <Skeleton className="h-64" />;
  if (isError) return <p className="text-danger">No se pudieron cargar los vuelos.</p>;

  const flights = showHistory ? history.data?.items ?? [] : query.data ?? [];
  const total = showHistory ? history.data?.total ?? 0 : flights.length;

  return (
    <div className="flex flex-col gap-3">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-xl font-semibold text-brand-900">
          {showHistory ? "Vuelos antiguos" : "Vuelos"} ({total})
        </h1>
        <Button type="button" variant="secondary" onClick={() => { setShowHistory((value) => !value); setPage(1); }}>
          {showHistory ? "Ver vuelos activos" : "Ver vuelos antiguos"}
        </Button>
      </div>
      <div className="overflow-x-auto">
        <table className="w-full border-collapse text-sm">
          <thead>
            <tr className="border-b border-border text-left text-text-muted">
              <th className="p-2">Ruta</th>
              <th className="p-2">Salida</th>
              <th className="p-2">Estado</th>
              <th className="p-2">Cambiar</th>
              <th className="p-2">Min. retraso</th>
              <th className="p-2">Reprogramar salida</th>
              <th className="p-2">Asientos</th>
            </tr>
          </thead>
          <tbody>
            {flights.map((flight) => (
              <tr key={flight.id} className="border-b border-border" data-testid={`flight-row-${flight.id}`}>
                <td className="p-2 font-medium text-brand-900">
                  {flight.origin} → {flight.destination}
                </td>
                <td className="p-2 tabular-nums text-text-muted">
                  {formatDate(flight.departure_at)} {formatTime(flight.departure_at)}
                </td>
                <td className="p-2">
                  <Badge tone={TONE[flight.status]}>{flight.status}</Badge>
                  {flight.status === "DELAYED" && flight.delay_minutes ? (
                    <span className="ml-2 text-text-muted">+{flight.delay_minutes} min</span>
                  ) : null}
                </td>
                <td className="p-2">
                  <select
                    aria-label={`Estado de ${flight.origin}-${flight.destination}`}
                    className="rounded-lg border border-border bg-surface px-2 py-1"
                    value={flight.status}
                    disabled={busy === flight.id || flight.status === "DEPARTED"}
                    onChange={(event) =>
                      void changeStatus(flight, event.target.value as Flight["status"])
                    }
                  >
                    {STATUSES.map((status) => (
                      <option key={status} value={status}>
                        {status}
                      </option>
                    ))}
                  </select>
                </td>
                <td className="p-2">
                  <input
                    aria-label={`Minutos de retraso para ${flight.origin}-${flight.destination}`}
                    className="w-20 rounded-lg border border-border bg-surface px-2 py-1"
                    inputMode="numeric"
                    value={delays[flight.id] ?? "15"}
                    disabled={busy === flight.id || flight.status === "DEPARTED"}
                    onChange={(event) =>
                      setDelays((prev) => ({ ...prev, [flight.id]: event.target.value }))
                    }
                  />
                </td>
                <td className="p-2">
                <div className="flex flex-wrap gap-2">
                  {[1, 2, 5].map((minutes) => (
                    <Button
                      key={minutes}
                      type="button"
                      size="sm"
                      disabled={busy === flight.id}
                      onClick={() => void reschedule(flight, minutes)}
                    >
                      Salir en {minutes} min
                    </Button>
                  ))}
                </div>
                </td>
                <td className="p-2">
                  <Link to={`/admin/flights/${flight.id}`} className="text-brand-600 underline">
                    Gestionar asientos
                  </Link>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {showHistory && history.data && history.data.total_pages > 0 ? (
        <nav className="flex items-center justify-center gap-3" aria-label="Paginación de vuelos antiguos">
          <Button size="sm" variant="ghost" disabled={page <= 1} onClick={() => setPage((value) => value - 1)}>Anterior</Button>
          <span className="text-sm text-text-muted">Página {page} de {history.data.total_pages}</span>
          <Button size="sm" variant="ghost" disabled={page >= history.data.total_pages} onClick={() => setPage((value) => value + 1)}>Siguiente</Button>
        </nav>
      ) : null}
      <p className="text-sm text-text-muted">
        Los cambios llegan a la lista pública y al mapa en tiempo real; no hace falta recargar.
      </p>
    </div>
  );
}
