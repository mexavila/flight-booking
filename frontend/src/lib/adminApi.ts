/**
 * Admin API client (Phase 7 test tool). Every call carries `X-Admin-Token`.
 * The token lives in `sessionStorage` only (never `localStorage`): closing the tab logs out.
 */
import { ApiClientError, type Flight } from "@/lib/api";

const API_URL = import.meta.env.VITE_API_URL ?? "http://localhost:8000";
const TOKEN_KEY = "fb_admin_token";

export function getAdminToken(): string | null {
  return sessionStorage.getItem(TOKEN_KEY);
}

export function setAdminToken(token: string): void {
  sessionStorage.setItem(TOKEN_KEY, token);
}

export function clearAdminToken(): void {
  sessionStorage.removeItem(TOKEN_KEY);
}

async function adminRequest<T>(path: string, init?: RequestInit): Promise<T> {
  const token = getAdminToken();
  const response = await fetch(`${API_URL}${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...(token ? { "X-Admin-Token": token } : {}),
      ...(init?.headers ?? {}),
    },
  });
  if (!response.ok) {
    let code = "UNKNOWN";
    let message = "Error inesperado";
    try {
      const body = (await response.json()) as { code?: string; message?: string };
      code = body.code ?? code;
      message = body.message ?? message;
    } catch {
      /* non-JSON error */
    }
    throw new ApiClientError(code, message, response.status);
  }
  if (response.status === 204) return undefined as T;
  return (await response.json()) as T;
}

export interface AdminSkipped {
  seat: string;
  reason: string;
}

export interface AdminResult {
  requested: number;
  applied: string[];
  skipped: AdminSkipped[];
  booking_code?: string | null;
}

export interface SeatSelectorBody {
  seats?: string[];
  count?: number;
  pick?: "random" | "first";
  all?: boolean;
}

export interface SimulationState {
  running: boolean;
  mode: "book" | "lock" | "mixed";
  interval_ms: number;
}

export const adminApi = {
  updateStatus: (
    flightId: string,
    status: string,
    delayMinutes = 0,
  ): Promise<unknown> =>
    adminRequest(`/api/admin/flights/${flightId}/status`, {
      method: "PATCH",
      body: JSON.stringify({ status, delay_minutes: delayMinutes }),
    }),

  reschedule: (flightId: string, minutesFromNow: number): Promise<Flight> =>
    adminRequest(`/api/admin/flights/${flightId}/reschedule`, {
      method: "POST",
      body: JSON.stringify({ minutes_from_now: minutesFromNow }),
    }),

  book: (flightId: string, body: SeatSelectorBody & { force?: boolean }): Promise<AdminResult> =>
    adminRequest(`/api/admin/flights/${flightId}/seats/book`, {
      method: "POST",
      body: JSON.stringify(body),
    }),

  lock: (
    flightId: string,
    body: SeatSelectorBody & { force?: boolean; ttl_seconds?: number },
  ): Promise<AdminResult> =>
    adminRequest(`/api/admin/flights/${flightId}/seats/lock`, {
      method: "POST",
      body: JSON.stringify(body),
    }),

  release: (flightId: string, body: SeatSelectorBody): Promise<{ released: string[] }> =>
    adminRequest(`/api/admin/flights/${flightId}/seats/release`, {
      method: "POST",
      body: JSON.stringify(body),
    }),

  reset: (flightId: string): Promise<{ cleared_bookings: number; cleared_locks: number }> =>
    adminRequest(`/api/admin/flights/${flightId}/reset`, { method: "POST" }),

  simulate: (
    flightId: string,
    action: "start" | "stop",
    mode: "book" | "lock" | "mixed" = "mixed",
    intervalMs = 1000,
  ): Promise<SimulationState> =>
    adminRequest(`/api/admin/flights/${flightId}/simulate`, {
      method: "POST",
      body: JSON.stringify({ action, mode, interval_ms: intervalMs }),
    }),

  listSimulations: (): Promise<
    { flight_id: string; mode: string; interval_ms: number; started_at: string }[]
  > => adminRequest("/api/admin/simulations"),
};

/** Spanish message for admin error codes (401/404 are the important ones). */
export function adminErrorMessage(code: string, status: number): string {
  if (status === 401 || code === "ADMIN_UNAUTHORIZED") {
    return "Token de administración inválido. Revísalo e inténtalo de nuevo.";
  }
  if (status === 404 || code === "ADMIN_DISABLED") {
    return "El panel de administración está deshabilitado en este servidor.";
  }
  return "No se pudo completar la acción de administración.";
}
