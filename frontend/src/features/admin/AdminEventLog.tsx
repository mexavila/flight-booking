import { useEffect, useState } from "react";
import { Card } from "@/components/Card";
import { useWebSocket } from "@/lib/useWebSocket";
import { flightSeatWsUrl, type RealtimeEvent } from "@/lib/ws";

interface LogRow {
  seq: number;
  type: string;
  seat: string;
  time: string;
}

const MAX_ROWS = 50;

/** Last 50 realtime events seen on this flight's channel (Phase 7 test tool). */
export function AdminEventLog({ flightId }: { flightId: string }) {
  const [rows, setRows] = useState<LogRow[]>([]);

  const handle = (event: RealtimeEvent) => {
    const payload = event.payload as { seat?: string; reason?: string };
    const seat = payload.seat ?? payload.reason ?? "—";
    setRows((prev) =>
      [
        {
          seq: event.seq,
          type: event.type,
          seat,
          time: new Date().toLocaleTimeString("es-CO"),
        },
        ...prev,
      ].slice(0, MAX_ROWS),
    );
  };

  useWebSocket(flightSeatWsUrl(flightId), handle);

  useEffect(() => {
    // Reset the log when switching flight.
    setRows([]);
  }, [flightId]);

  return (
    <Card className="flex flex-col gap-2">
      <h2 className="text-base font-semibold text-brand-900">Eventos en vivo</h2>
      {rows.length === 0 ? (
        <p className="text-sm text-text-muted">Aún no hay eventos.</p>
      ) : (
        <ul className="max-h-64 overflow-y-auto text-sm" data-testid="admin-event-log">
          {rows.map((row, index) => (
            <li key={`${row.seq}-${row.type}-${index}`} className="flex justify-between gap-2 border-b border-border py-1">
              <span className="tabular-nums text-text-muted">{row.time}</span>
              <span className="font-medium text-brand-900">{row.type}</span>
              <span>{row.seat}</span>
              <span className="tabular-nums text-text-muted">#{row.seq}</span>
            </li>
          ))}
        </ul>
      )}
    </Card>
  );
}
