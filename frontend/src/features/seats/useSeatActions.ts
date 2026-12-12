import { useMutation, useQueryClient } from "@tanstack/react-query";
import { ApiClientError, api, type SeatMapDto } from "@/lib/api";
import { seatMapQueryKey } from "@/features/seats/useSeatMap";

const MESSAGES: Record<string, string> = {
  SEAT_LOCKED: "Ese asiento acaba de ser bloqueado por otra persona.",
  SEAT_BOOKED: "Ese asiento ya está reservado.",
  MAX_SEATS: "Puedes bloquear como máximo 4 asientos.",
  FLIGHT_NOT_BOOKABLE: "Este vuelo no admite reservas.",
  SEAT_INVALID: "Asiento inválido.",
};

export function messageForError(error: unknown): string {
  if (error instanceof ApiClientError) {
    return MESSAGES[error.code] ?? error.message;
  }
  return "No se pudo completar la acción. Intenta de nuevo.";
}

function patchSeat(data: SeatMapDto | undefined, seat: string, next: SeatMapDto["seats"][number]): SeatMapDto | undefined {
  if (!data) return data;
  return { ...data, seats: data.seats.map((s) => (s.seat === seat ? next : s)) };
}

export function useSeatActions(flightId: string, notify: (message: string, tone?: "success" | "warning" | "danger" | "neutral") => void) {
  const queryClient = useQueryClient();
  const key = seatMapQueryKey(flightId);

  const lock = useMutation({
    mutationFn: (seat: string) => api.lockSeat(flightId, seat),
    onSuccess: (result, seat) => {
      if (result.expires_at_ms === 0) {
        queryClient.setQueryData<SeatMapDto>(key, (old) =>
          patchSeat(old, seat, { seat, state: "AVAILABLE", locked_until: null, mine: false }),
        );
        return;
      }
      queryClient.setQueryData<SeatMapDto>(key, (old) =>
        patchSeat(old, seat, {
          seat,
          state: "LOCKED",
          locked_until: new Date(result.expires_at_ms).toISOString(),
          mine: true,
        }),
      );
    },
    onError: (error) => {
      notify(messageForError(error), "danger");
      void queryClient.invalidateQueries({ queryKey: key });
    },
  });

  return { lock };
}
