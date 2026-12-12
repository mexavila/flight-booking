import { useEffect, useMemo, useRef, useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { Seat, type SeatVisual } from "@/features/seats/Seat";
import { seatMapQueryKey, useSeatMap } from "@/features/seats/useSeatMap";
import { aisleIndex } from "@/features/seats/layout";
import { useWebSocket } from "@/lib/useWebSocket";
import { flightSeatWsUrl, type RealtimeEvent } from "@/lib/ws";
import type { Flight, SeatMapDto } from "@/lib/api";

interface SeatMapProps {
  flight: Flight;
  onSeatClick: (seat: string) => void;
}

function visualFor(seat: { state: string; mine: boolean }): SeatVisual {
  if (seat.state === "BOOKED") return "BOOKED";
  if (seat.state === "LOCKED") return seat.mine ? "MINE" : "LOCKED";
  return "AVAILABLE";
}

/**
 * Renders the seat grid from the TanStack Query cache (source of truth for server state),
 * and patches that same cache from WebSocket deltas so live changes re-render instantly.
 */
export function SeatMap({ flight, onSeatClick }: SeatMapProps) {
  const queryClient = useQueryClient();
  const key = seatMapQueryKey(flight.id);
  const { data } = useSeatMap(flight.id);
  const seqRef = useRef(data?.seq ?? 0);
  const [flash, setFlash] = useState<string | null>(null);

  useEffect(() => {
    if (data) seqRef.current = data.seq;
  }, [data]);

  const flashSeat = (seat: string) => {
    setFlash(seat);
    setTimeout(() => setFlash((current) => (current === seat ? null : current)), 600);
  };

  const handle = (event: RealtimeEvent) => {
    if (event.type === "snapshot") {
      queryClient.setQueryData<SeatMapDto>(key, event.payload as unknown as SeatMapDto);
      return;
    }
    if (event.type === "flight.resync") {
      seqRef.current = 0;
      void queryClient.invalidateQueries({ queryKey: key });
      if (event.payload.reason === "departed") {
        void queryClient.invalidateQueries({ queryKey: ["flight", flight.id] });
      }
      return;
    }
    if (event.type === "flight.updated" && event.payload.status === "CANCELLED") {
      void queryClient.invalidateQueries({ queryKey: ["flight", flight.id] });
    }
    if (event.seq > seqRef.current + 1) {
      void queryClient.invalidateQueries({ queryKey: key });
      return;
    }
    seqRef.current = Math.max(seqRef.current, event.seq);
    const payload = event.payload as { seat?: string };
    if (!payload.seat) return;
    if (event.type === "seat.locked") {
      queryClient.setQueryData<SeatMapDto>(key, (old) =>
        old && {
          ...old,
          seats: old.seats.map((s) =>
            s.seat === payload.seat ? { ...s, state: "LOCKED", mine: false } : s,
          ),
        },
      );
      flashSeat(payload.seat);
    } else if (event.type === "seat.released") {
      queryClient.setQueryData<SeatMapDto>(key, (old) =>
        old && {
          ...old,
          seats: old.seats.map((s) =>
            s.seat === payload.seat
              ? { ...s, state: "AVAILABLE", mine: false, locked_until: null }
              : s,
          ),
        },
      );
      flashSeat(payload.seat);
    } else if (event.type === "seat.booked") {
      queryClient.setQueryData<SeatMapDto>(key, (old) =>
        old && {
          ...old,
          seats: old.seats.map((s) =>
            s.seat === payload.seat ? { ...s, state: "BOOKED", mine: false } : s,
          ),
        },
      );
    }
  };

  useWebSocket(flightSeatWsUrl(flight.id), handle);

  const rows = useMemo(() => {
    const byRow = new Map<number, SeatMapDto["seats"]>();
    for (const seat of data?.seats ?? []) {
      const row = Number(seat.seat.replace(/[A-Z]/g, ""));
      if (!byRow.has(row)) byRow.set(row, []);
      byRow.get(row)!.push(seat);
    }
    return [...byRow.entries()].sort(([a], [b]) => a - b);
  }, [data]);

  const aisle = aisleIndex(flight.seat_cols);

  return (
    <div className="overflow-x-auto" role="group" aria-label="Mapa de asientos">
      <div className="inline-flex flex-col gap-1">
        {rows.map(([rowNumber, seats]) => (
          <div key={rowNumber} className="flex items-center gap-1">
            <span className="w-6 text-right text-xs text-text-muted" aria-hidden="true">
              {rowNumber}
            </span>
            {seats.map((seat, index) => (
              <span key={seat.seat} className={index === aisle ? "ml-6" : undefined}>
                <Seat
                  seat={seat.seat}
                  state={flight.status === "DEPARTED" ? "DISABLED" : visualFor(seat)}
                  onClick={onSeatClick}
                  countdown={seat.mine && seat.locked_until ? seat.locked_until : undefined}
                  flash={flash === seat.seat}
                />
              </span>
            ))}
          </div>
        ))}
      </div>
    </div>
  );
}
