import { useMutation, useQuery } from "@tanstack/react-query";
import { api, type BookingDto, type ConfirmBookingPayload } from "@/lib/api";

export function useBooking(code: string) {
  return useQuery<BookingDto>({
    queryKey: ["booking", code],
    queryFn: () => api.getBooking(code),
    enabled: Boolean(code),
  });
}

export function useConfirmBooking() {
  return useMutation<BookingDto, unknown, ConfirmBookingPayload>({
    mutationFn: (payload) => api.confirmBooking(payload),
  });
}
