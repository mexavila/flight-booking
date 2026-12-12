import { useState, type ReactNode } from "react";
import { Button } from "@/components/Button";
import { Card } from "@/components/Card";
import { AsyncState } from "@/components/AsyncState";
import { AdminEventLog } from "@/features/admin/AdminEventLog";
import { AdminSimulation } from "@/features/admin/AdminSimulation";
import { OccupancyDashboard } from "@/features/dashboard/OccupancyDashboard";
import { Seat } from "@/features/seats/Seat";
import { useSeatMap } from "@/features/seats/useSeatMap";
import type { SeatState } from "@/lib/api";
import { adminApi } from "@/lib/adminApi";

type AdminAction = "book" | "lock";

export function AdminSeatManager({ flightId }: { flightId: string }) {
  const query = useSeatMap(flightId);
  const [selected, setSelected] = useState<Set<string>>(new Set());
  const [action, setAction] = useState<AdminAction>("book");
  const [busy, setBusy] = useState(false);
  const [lastMessage, setLastMessage] = useState<string | null>(null);
  const [confirmReset, setConfirmReset] = useState(false);

  const toggle = (seat: string) =>
    setSelected((prev) => {
      const next = new Set(prev);
      if (next.has(seat)) next.delete(seat);
      else next.add(seat);
      return next;
    });

  const run = async (call: () => Promise<unknown>, ok: string) => {
    setBusy(true);
    try {
      await call();
      setLastMessage(ok);
      setSelected(new Set());
    } catch {
      setLastMessage("La acción de administración falló.");
    } finally {
      setBusy(false);
    }
  };

  if (query.isLoading) return <AsyncState isLoading isError={false} />;
  if (query.isError || !query.data) {
    return (
      <AsyncState
        isLoading={false}
        isError
        errorMessage="No se pudo cargar el mapa de asientos."
        onRetry={() => void query.refetch()}
      />
    );
  }

  const seats = query.data.seats;
  const rows = new Map<number, typeof seats>();
  for (const seat of seats) {
    const row = Number(seat.seat.replace(/[A-Z]/g, ""));
    if (!rows.has(row)) rows.set(row, []);
    rows.get(row)!.push(seat);
  }

  const applySelected = () => {
    const seats = [...selected];
    if (seats.length === 0) return;
    if (action === "book") {
      void run(() => adminApi.book(flightId, { seats }), `${seats.length} asiento(s) reservados.`);
    } else {
      void run(
        () => adminApi.lock(flightId, { seats, ttl_seconds: 60 }),
        `${seats.length} asiento(s) bloqueados.`,
      );
    }
  };

  return (
    <div className="flex flex-col gap-4">
      <h1 className="text-xl font-semibold text-brand-900">Gestión de asientos</h1>
      <OccupancyDashboard flightId={flightId} />

      <Card className="flex flex-col gap-3">
        <div className="flex flex-wrap items-center gap-2">
          <label className="text-sm text-text-muted" htmlFor="admin-action">
            Acción sobre la selección
          </label>
          <select
            id="admin-action"
            className="rounded-lg border border-border bg-surface px-2 py-1 text-sm"
            value={action}
            onChange={(event) => setAction(event.target.value as AdminAction)}
          >
            <option value="book">Reservar</option>
            <option value="lock">Bloquear</option>
          </select>
          <Button size="sm" disabled={busy || selected.size === 0} onClick={applySelected}>
            Aplicar ({selected.size})
          </Button>
          <Button
            size="sm"
            variant="secondary"
            disabled={busy}
            onClick={() =>
              void run(
                () => adminApi.release(flightId, { all: true }),
                "Bloqueos liberados.",
              )
            }
          >
            Liberar bloqueos
          </Button>
          <Button
            size="sm"
            variant="secondary"
            disabled={busy}
            onClick={() =>
              void run(
                () => adminApi.book(flightId, { count: 10, pick: "random" }),
                "10 asientos aleatorios reservados.",
              )
            }
          >
            Llenar 10 aleatorios
          </Button>
          <Button
            size="sm"
            variant="secondary"
            disabled={busy}
            onClick={() => void run(() => adminApi.book(flightId, { all: true }), "Vuelo lleno.")}
          >
            Llenar todo
          </Button>
          <Button
            size="sm"
            variant="secondary"
            disabled={busy}
            onClick={() =>
              void run(
                () => adminApi.lock(flightId, { count: 10, pick: "random", ttl_seconds: 60 }),
                "10 asientos aleatorios bloqueados.",
              )
            }
          >
            Bloquear 10
          </Button>
          <Button size="sm" variant="danger" disabled={busy} onClick={() => setConfirmReset(true)}>
            Reiniciar vuelo
          </Button>
        </div>
        {lastMessage && <p className="text-sm text-text-muted">{lastMessage}</p>}
      </Card>

      {confirmReset && (
        <Card className="flex flex-col gap-2 border-danger">
          <p role="alert" className="text-danger">
            Reiniciar borra todas las reservas y bloqueos de este vuelo. ¿Continuar?
          </p>
          <div className="flex gap-2">
            <Button
              size="sm"
              variant="danger"
              onClick={() => {
                setConfirmReset(false);
                void run(() => adminApi.reset(flightId), "Vuelo reiniciado.");
              }}
            >
              Sí, reiniciar
            </Button>
            <Button size="sm" variant="ghost" onClick={() => setConfirmReset(false)}>
              Cancelar
            </Button>
          </div>
        </Card>
      )}

      <Card>
        <SeatGrid
          rows={rows}
          renderSeat={(seat, state) => (
            <Seat
              seat={seat}
              state={selected.has(seat) ? "MINE" : state}
              onClick={() => toggle(seat)}
              flash={selected.has(seat)}
            />
          )}
        />
      </Card>

      <AdminSimulation flightId={flightId} />
      <AdminEventLog flightId={flightId} />
    </div>
  );
}

function SeatGrid({
  rows,
  renderSeat,
}: {
  rows: Map<number, { seat: string; state: SeatState }[]>;
  renderSeat: (seat: string, state: SeatState) => ReactNode;
}) {
  return (
    <div className="flex flex-col gap-1" role="group" aria-label="Mapa de asientos (admin)">
      {[...rows.entries()]
        .sort(([a], [b]) => a - b)
        .map(([row, seats]) => (
          <div key={row} className="flex items-center gap-1">
            <span className="w-6 text-right text-xs text-text-muted" aria-hidden="true">
              {row}
            </span>
            {seats.map((seat) => (
              <span key={seat.seat}>{renderSeat(seat.seat, seat.state)}</span>
            ))}
          </div>
        ))}
    </div>
  );
}
