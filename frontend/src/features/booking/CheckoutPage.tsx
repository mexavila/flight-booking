import { useQuery } from "@tanstack/react-query";
import { useLocation, useNavigate } from "react-router-dom";
import { Card } from "@/components/Card";
import {
  CheckoutForm,
  type CheckoutValues,
  type FieldErrors,
} from "@/features/booking/CheckoutForm";
import { bookingErrorMessage } from "@/features/booking/messages";
import { useConfirmBooking } from "@/features/booking/useBooking";
import { api, ApiClientError } from "@/lib/api";
import { formatDate, formatTime } from "@/lib/format";

interface CheckoutState {
  flightId?: string;
  seats?: string[];
}

export function CheckoutPage() {
  const location = useLocation();
  const navigate = useNavigate();
  const state = (location.state ?? {}) as CheckoutState;
  const confirm = useConfirmBooking();
  const flightQuery = useQuery({
    queryKey: ["flight", state.flightId],
    queryFn: () => api.getFlight(state.flightId!),
    enabled: Boolean(state.flightId),
  });

  if (!state.flightId || !state.seats || state.seats.length === 0) {
    return (
      <main className="mx-auto max-w-6xl p-4 md:p-8">
        <p className="text-text-muted">No hay asientos seleccionados.</p>
      </main>
    );
  }

  const bookingError = confirm.error instanceof ApiClientError ? confirm.error : null;
  const errorCode = bookingError?.code ?? null;
  const serverErrors: FieldErrors = {};
  if (bookingError?.status === 422) {
    const fieldMap: Record<string, keyof CheckoutValues> = {
      name: "name",
      email: "email",
      card_number: "number",
      expiry: "expiry",
      cvv: "cvv",
    };
    for (const [field, message] of Object.entries(bookingError.fields ?? {})) {
      const checkoutField = fieldMap[field];
      if (checkoutField) serverErrors[checkoutField] = message;
    }
  }

  const submit = (values: CheckoutValues) => {
    confirm.mutate(
      {
        flight_id: state.flightId!,
        seats: state.seats!,
        passenger: { name: values.name, email: values.email },
        payment: {
          card_number: values.number,
          expiry: values.expiry,
          cvv: values.cvv,
        },
      },
      {
        onSuccess: (booking) => navigate(`/ticket/${booking.code}`, { replace: true }),
      },
    );
  };

  return (
    <main className="mx-auto flex max-w-3xl flex-col gap-4 p-4 md:p-8">
      <h1 className="text-xl font-semibold text-brand-900">Pago</h1>
      <p className="text-sm text-text-muted">Asientos: {state.seats.join(", ")}</p>
      {flightQuery.data && (
        <p className="text-sm text-text-muted">
          Salida: {formatDate(flightQuery.data.departure_at)} · {formatTime(flightQuery.data.departure_at)}
        </p>
      )}
      {errorCode && (
        <Card className="border-danger">
          <p role="alert" className="text-danger">
            {bookingError?.status === 422
              ? bookingError.message
              : bookingErrorMessage(errorCode)}
          </p>
          <button
            type="button"
            className="mt-2 text-sm text-brand-600 underline"
            onClick={() =>
              navigate(errorCode === "FLIGHT_DEPARTED" ? "/" : `/flights/${state.flightId}`)
            }
          >
            {errorCode === "FLIGHT_DEPARTED" ? "Volver al buscador" : "Volver al mapa de asientos"}
          </button>
        </Card>
      )}
      <CheckoutForm
        onSubmit={submit}
        pending={confirm.isPending}
        serverErrors={serverErrors}
      />
    </main>
  );
}
