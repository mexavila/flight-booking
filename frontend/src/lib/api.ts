import type { components } from "../../../shared/api-types";

const API_URL = import.meta.env.VITE_API_URL ?? "http://localhost:8000";

export function getSessionId(): string {
  const key = "fb_session_id";
  let id = sessionStorage.getItem(key);
  if (!id) {
    id = crypto.randomUUID();
    sessionStorage.setItem(key, id);
  }
  return id;
}

export type ApiError = components["schemas"]["ErrorBody"];

export class ApiClientError extends Error {
  code: string;
  status: number;
  fields?: Record<string, string>;

  constructor(
    code: string,
    message: string,
    status: number,
    fields?: Record<string, string>,
  ) {
    super(message);
    this.code = code;
    this.status = status;
    this.fields = fields;
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_URL}${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      "X-Session-Id": getSessionId(),
      ...(init?.headers ?? {}),
    },
  });
  if (!response.ok) {
    let body: ApiError = { code: "UNKNOWN", message: "Error inesperado" };
    try {
      body = (await response.json()) as ApiError;
    } catch {
      /* non-JSON error */
    }
    throw new ApiClientError(
      body.code,
      body.message,
      response.status,
      body.fields ?? undefined,
    );
  }
  if (response.status === 204) {
    return undefined as T;
  }
  return (await response.json()) as T;
}

export interface Flight {
  id: string;
  origin: string;
  destination: string;
  departure_at: string;
  price: number;
  status: "SCHEDULED" | "DELAYED" | "CANCELLED" | "SOLD_OUT" | "DEPARTED";
  seat_rows: number;
  seat_cols: string;
  delay_minutes?: number;
  effective_departure_at?: string | null;
}

export interface SearchParams {
  origin?: string;
  destination?: string;
  date?: string;
  includeDeparted?: boolean;
}

export interface PaginatedFlights {
  items: Flight[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export type SeatState = "AVAILABLE" | "LOCKED" | "BOOKED";

export interface SeatDto {
  seat: string;
  state: SeatState;
  locked_until: string | null;
  mine: boolean;
}

export interface OccupancyDto {
  available: number;
  locked: number;
  booked: number;
  total: number;
}

export interface SeatMapDto {
  seats: SeatDto[];
  occupancy: OccupancyDto;
  seq: number;
}

export interface BookingDto {
  code: string;
  flight_id: string;
  seats: string[];
  passenger_name: string;
  passenger_email: string;
  total: number;
  created_at: string;
}

export type ConfirmBookingPayload = components["schemas"]["ConfirmBookingIn"];

export const api = {
  searchFlights: (params: SearchParams): Promise<Flight[]> => {
    const query = new URLSearchParams();
    if (params.origin) query.set("origin", params.origin);
    if (params.destination) query.set("destination", params.destination);
    if (params.date) query.set("date", params.date);
    if (params.includeDeparted) query.set("include_departed", "true");
    const qs = query.toString();
    return request<Flight[]>(`/api/flights${qs ? `?${qs}` : ""}`);
  },
  historyFlights: (params: SearchParams, page: number, pageSize = 20): Promise<PaginatedFlights> => {
    const query = new URLSearchParams({ page: String(page), page_size: String(pageSize) });
    if (params.origin) query.set("origin", params.origin);
    if (params.destination) query.set("destination", params.destination);
    if (params.date) query.set("date", params.date);
    return request<PaginatedFlights>(`/api/flights/history?${query.toString()}`);
  },
  getFlight: (id: string): Promise<Flight> => request<Flight>(`/api/flights/${id}`),
  getSeats: (flightId: string): Promise<SeatMapDto> =>
    request<SeatMapDto>(`/api/flights/${flightId}/seats`),
  lockSeat: (flightId: string, seat: string): Promise<{ expires_at_ms: number }> =>
    request<{ expires_at_ms: number }>(`/api/flights/${flightId}/seats/${seat}/lock`, {
      method: "POST",
    }),
  releaseSeat: (flightId: string, seat: string): Promise<void> =>
    request<void>(`/api/flights/${flightId}/seats/${seat}/lock`, { method: "DELETE" }),
  confirmBooking: (payload: ConfirmBookingPayload): Promise<BookingDto> =>
    request<BookingDto>("/api/bookings", { method: "POST", body: JSON.stringify(payload) }),
  getBooking: (code: string): Promise<BookingDto> => request<BookingDto>(`/api/bookings/${code}`),
  getOccupancy: (flightId: string): Promise<OccupancyDto> =>
    request<OccupancyDto>(`/api/flights/${flightId}/occupancy`),
};
