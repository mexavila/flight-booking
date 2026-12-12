import { useQuery } from "@tanstack/react-query";
import { useNavigate, useParams } from "react-router-dom";
import { Card } from "@/components/Card";
import { Button } from "@/components/Button";
import { Skeleton } from "@/components/Skeleton";
import { useToast } from "@/components/Toast";
import { Legend } from "@/features/seats/Legend";
import { SeatMap } from "@/features/seats/SeatMap";
import { SeatSummary } from "@/features/seats/SeatSummary";
import { useSeatActions } from "@/features/seats/useSeatActions";
import { useSeatMap } from "@/features/seats/useSeatMap";
import { api, type Flight } from "@/lib/api";
import { formatCOP, formatDate, formatTime } from "@/lib/format";

export function SeatMapPage() {
  const { id = "" } = useParams();
  const navigate = useNavigate();
  const { notify } = useToast();
  const flightQuery = useQuery<Flight>({ queryKey: ["flight", id], queryFn: () => api.getFlight(id) });
  const seatQuery = useSeatMap(id);
  const { lock } = useSeatActions(id, notify);

  if (flightQuery.isLoading || seatQuery.isLoading) {
    return (
      <main className="mx-auto max-w-6xl p-4 md:p-8">
        <Skeleton className="h-8 w-64" />
        <Skeleton className="mt-4 h-96" />
      </main>
    );
  }
  if (flightQuery.isError || seatQuery.isError || !flightQuery.data || !seatQuery.data) {
    return (
      <main className="mx-auto max-w-6xl p-4 md:p-8">
        <p className="text-danger">No se pudo cargar el vuelo o sus asientos.</p>
      </main>
    );
  }

  const flight = flightQuery.data;
  const mine = seatQuery.data.seats.filter((s) => s.mine);

  if (flight.status === "CANCELLED") {
    return (
      <main className="mx-auto max-w-6xl p-4 md:p-8">
        <Card className="flex flex-col items-start gap-4">
          <h1 className="text-xl font-semibold text-danger">Vuelo cancelado</h1>
          <p role="alert">Este vuelo fue cancelado. No puedes continuar con la reserva.</p>
          <Button onClick={() => navigate("/")}>Volver a ver vuelos</Button>
        </Card>
      </main>
    );
  }

  return (
    <main className="mx-auto flex max-w-6xl flex-col gap-6 p-4 md:p-8">
      <Card className="flex flex-wrap items-center justify-between gap-2">
        <h1 className="text-xl font-semibold text-brand-900">
          {flight.origin} → {flight.destination}
        </h1>
        <p className="text-sm text-text-muted">
          {formatDate(flight.departure_at)} · {formatTime(flight.departure_at)} ·{" "}
          {formatCOP(flight.price)}
        </p>
      </Card>
      {flight.status === "DEPARTED" && (
        <Card className="border-border bg-border text-text-muted">
          <p role="alert">Este vuelo ya salió. No es posible reservar.</p>
        </Card>
      )}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-[1fr_320px]">
        <div className="flex flex-col gap-4">
          <Legend />
          <SeatMap flight={flight} onSeatClick={(seat) => lock.mutate(seat)} />
        </div>
        <SeatSummary
          flight={flight}
          mine={mine}
          onCheckout={() =>
            navigate("/checkout", {
              state: { flightId: flight.id, seats: mine.map((s) => s.seat) },
            })
          }
        />
      </div>
    </main>
  );
}
