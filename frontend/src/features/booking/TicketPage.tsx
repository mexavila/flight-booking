import { useParams } from "react-router-dom";
import { Skeleton } from "@/components/Skeleton";
import { TicketView } from "@/features/booking/TicketView";
import { useBooking } from "@/features/booking/useBooking";

export function TicketPage() {
  const { code = "" } = useParams();
  const query = useBooking(code);

  if (query.isLoading) {
    return (
      <main className="mx-auto max-w-3xl p-4 md:p-8">
        <Skeleton className="h-40" />
      </main>
    );
  }
  if (query.isError || !query.data) {
    return (
      <main className="mx-auto max-w-3xl p-4 md:p-8">
        <p className="text-danger">No se encontró la reserva.</p>
      </main>
    );
  }
  return (
    <main className="mx-auto flex max-w-3xl flex-col gap-4 p-4 md:p-8">
      <h1 className="text-xl font-semibold text-brand-900">Tu reserva</h1>
      <TicketView booking={query.data} />
    </main>
  );
}
