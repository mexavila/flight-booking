import { Link } from "react-router-dom";
import { Button } from "@/components/Button";
import { Card } from "@/components/Card";
import { formatCOP } from "@/lib/format";
import type { Flight, SeatDto } from "@/lib/api";

export function SeatSummary({
  flight,
  mine,
  onCheckout,
}: {
  flight: Flight;
  mine: SeatDto[];
  onCheckout: () => void;
}) {
  const total = mine.length * flight.price;
  return (
    <Card className="flex flex-col gap-3">
      <h2 className="text-base font-semibold text-brand-900">Tu selección</h2>
      {flight.status === "DEPARTED" ? (
        <Button disabled>No disponible</Button>
      ) : mine.length === 0 ? (
        <p className="text-sm text-text-muted">Aún no has seleccionado asientos.</p>
      ) : (
        <>
          <ul className="flex flex-wrap gap-2">
            {mine.map((seat) => (
              <li key={seat.seat} className="rounded-md bg-brand-100 px-2 py-1 text-sm text-brand-900">
                {seat.seat}
              </li>
            ))}
          </ul>
          <p className="text-sm text-text-muted">
            {mine.length} asiento(s) · <span className="font-medium text-text">{formatCOP(total)}</span>
          </p>
          <Button onClick={onCheckout}>Continuar al pago</Button>
        </>
      )}
      <Link to={`/dashboard/${flight.id}`} className="text-sm text-brand-600 underline">
        Ver ocupación del vuelo
      </Link>
    </Card>
  );
}
