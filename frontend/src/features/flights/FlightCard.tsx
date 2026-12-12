import { Link } from "react-router-dom";
import { Badge } from "@/components/Badge";
import { Button } from "@/components/Button";
import { Card } from "@/components/Card";
import type { Flight } from "@/lib/api";
import { formatCOP, formatDate, formatTime } from "@/lib/format";

const STATUS_LABEL: Record<Flight["status"], string> = {
  SCHEDULED: "A tiempo",
  DELAYED: "Retrasado",
  CANCELLED: "Cancelado",
  SOLD_OUT: "Agotado",
  DEPARTED: "Ya salió",
};

const STATUS_TONE: Record<Flight["status"], "success" | "warning" | "danger" | "neutral"> = {
  SCHEDULED: "success",
  DELAYED: "warning",
  CANCELLED: "danger",
  SOLD_OUT: "neutral",
  DEPARTED: "neutral",
};

export function FlightCard({ flight }: { flight: Flight }) {
  const bookable = flight.status === "SCHEDULED" || flight.status === "DELAYED";
  return (
    <Card className="flex flex-col gap-3">
      <div className="flex items-center justify-between">
        <span className="text-lg font-semibold text-brand-900">
          {flight.origin} → {flight.destination}
        </span>
        <Badge tone={STATUS_TONE[flight.status]}>
          {flight.status === "DEPARTED" ? "✈ " : ""}
          {STATUS_LABEL[flight.status]}
        </Badge>
      </div>
      <div className="flex flex-wrap items-center gap-4 text-sm text-text-muted">
        <span>{formatDate(flight.departure_at)}</span>
        <span>{formatTime(flight.departure_at)}</span>
        {flight.status === "DELAYED" && flight.delay_minutes ? (
          <span className="font-medium text-warning">+{flight.delay_minutes} min</span>
        ) : null}
        <span className="font-medium text-text">{formatCOP(flight.price)}</span>
      </div>
      <div>
        {bookable ? (
          <Link
            to={`/flights/${flight.id}`}
            className="inline-flex rounded-md bg-brand-600 px-4 py-2 text-sm font-medium text-white hover:opacity-90"
          >
            Elegir asiento
          </Link>
        ) : flight.status === "DEPARTED" ? (
          <Button type="button" disabled>
            No disponible
          </Button>
        ) : (
          <span className="text-sm text-text-muted">No disponible</span>
        )}
      </div>
    </Card>
  );
}
