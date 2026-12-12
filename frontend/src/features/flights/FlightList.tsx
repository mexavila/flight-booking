import { FlightCard } from "@/features/flights/FlightCard";
import { Skeleton } from "@/components/Skeleton";
import type { Flight } from "@/lib/api";

interface FlightListProps {
  flights: Flight[] | undefined;
  isLoading: boolean;
  isError: boolean;
}

export function FlightList({ flights, isLoading, isError }: FlightListProps) {
  if (isLoading) {
    return (
      <div className="grid grid-cols-1 gap-3 md:grid-cols-2" aria-busy="true">
        <Skeleton className="h-32" />
        <Skeleton className="h-32" />
      </div>
    );
  }
  if (isError) {
    return <p className="text-danger">No se pudieron cargar los vuelos. Intenta de nuevo.</p>;
  }
  if (!flights || flights.length === 0) {
    return <p className="text-text-muted">No hay vuelos para esta búsqueda.</p>;
  }
  return (
    <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
      {flights.map((flight) => (
        <FlightCard key={flight.id} flight={flight} />
      ))}
    </div>
  );
}
