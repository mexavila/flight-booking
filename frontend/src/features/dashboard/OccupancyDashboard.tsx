import { useEffect, useRef } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { Stat } from "@/features/dashboard/Stat";
import { occupancyQueryKey, useOccupancy } from "@/features/dashboard/useOccupancy";
import { useWebSocket } from "@/lib/useWebSocket";
import { flightSeatWsUrl, type RealtimeEvent } from "@/lib/ws";
import type { OccupancyDto } from "@/lib/api";

export function OccupancyDashboard({ flightId }: { flightId: string }) {
  const queryClient = useQueryClient();
  const query = useOccupancy(flightId);
  const seqRef = useRef(0);

  const handle = (event: RealtimeEvent) => {
    if (event.type === "flight.resync") {
      // Admin reset/bulk: refetch the authoritative occupancy instead of patching deltas.
      void queryClient.invalidateQueries({ queryKey: occupancyQueryKey(flightId) });
      return;
    }
    if (event.type === "flight.occupancy") {
      queryClient.setQueryData<OccupancyDto>(
        occupancyQueryKey(flightId),
        event.payload as unknown as OccupancyDto,
      );
      return;
    }
    if (event.type === "snapshot") {
      const payload = event.payload as { occupancy?: OccupancyDto };
      if (payload.occupancy) {
        queryClient.setQueryData<OccupancyDto>(occupancyQueryKey(flightId), payload.occupancy);
      }
      return;
    }
    if (event.seq > seqRef.current + 1) {
      void queryClient.invalidateQueries({ queryKey: occupancyQueryKey(flightId) });
    }
    seqRef.current = Math.max(seqRef.current, event.seq);
  };

  useWebSocket(flightSeatWsUrl(flightId), handle);

  useEffect(() => {
    if (query.data) seqRef.current = 0;
  }, [query.data]);

  if (query.isLoading) return <p className="text-text-muted">Cargando ocupación…</p>;
  if (query.isError || !query.data) return <p className="text-danger">No se pudo cargar la ocupación.</p>;

  const { available, locked, booked, total } = query.data;
  const pct = (n: number) => (total === 0 ? 0 : Math.round((n / total) * 100));

  return (
    <div className="flex flex-col gap-4">
      <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
        <Stat label="Disponibles" value={available} testId="stat-available" />
        <Stat label="Bloqueados" value={locked} testId="stat-locked" />
        <Stat label="Reservados" value={booked} testId="stat-booked" />
        <Stat label="Total" value={total} testId="stat-total" />
      </div>
      <div
        className="flex h-4 w-full overflow-hidden rounded-full border border-border"
        role="img"
        aria-label={`Ocupación: ${pct(booked)}% reservado, ${pct(locked)}% bloqueado`}
      >
        <div className="bg-seat-booked" style={{ width: `${pct(booked)}%` }} />
        <div className="bg-seat-locked" style={{ width: `${pct(locked)}%` }} />
        <div className="bg-seat-available" style={{ width: `${pct(available)}%` }} />
      </div>
    </div>
  );
}
