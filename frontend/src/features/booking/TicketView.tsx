import { Card } from "@/components/Card";
import type { BookingDto } from "@/lib/api";
import { formatCOP, formatDate } from "@/lib/format";

export function TicketView({ booking }: { booking: BookingDto }) {
  return (
    <Card className="flex flex-col gap-3">
      <p className="text-sm text-text-muted">Código de reserva</p>
      <p className="text-2xl font-semibold tabular-nums text-brand-900" data-testid="booking-code">
        {booking.code}
      </p>
      <dl className="grid grid-cols-2 gap-2 text-sm">
        <dt className="text-text-muted">Pasajero</dt>
        <dd>{booking.passenger_name}</dd>
        <dt className="text-text-muted">Asientos</dt>
        <dd>{booking.seats.join(", ")}</dd>
        <dt className="text-text-muted">Total</dt>
        <dd className="font-medium tabular-nums">{formatCOP(booking.total)}</dd>
        <dt className="text-text-muted">Fecha de compra</dt>
        <dd>{formatDate(booking.created_at)}</dd>
      </dl>
    </Card>
  );
}
