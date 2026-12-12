import { FlightCard } from "@/features/flights/FlightCard";
import { AsyncState } from "@/components/AsyncState";
import { Skeleton } from "@/components/Skeleton";
import type { Flight } from "@/lib/api";

interface FlightListProps {
  flights: Flight[] | undefined;
  isLoading: boolean;
  isError: boolean;
  onRetry?: () => void;
}

export function FlightList({ flights, isLoading, isError, onRetry }: FlightListProps) {
  if (isLoading) {
    return (
      <div className="grid grid-cols-1 gap-3 md:grid-cols-2" aria-busy="true">
        <Skeleton className="h-32" />
        <Skeleton className="h-32" />
      </div>
    );
  }
  if (isError) {
    return (
      <AsyncState
        isLoading={false}
        isError
        errorMessage="No se pudieron cargar los vuelos."
        onRetry={onRetry}
      />
    );
  }
  if (!flights || flights.length === 0) {
    return (
      <AsyncState isLoading={false} isError={false} isEmpty emptyMessage="No hay vuelos para esta búsqueda." />
    );
  }
  return (
    <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
      {flights.map((flight) => (
        <FlightCard key={flight.id} flight={flight} />
      ))}
    </div>
  );
}
