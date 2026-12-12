import { QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { ToastProvider } from "@/components/Toast";
import { SeatMapPage } from "@/features/seats/SeatMapPage";
import { installMockWebSocket, makeQueryClient, MockWebSocket } from "../test-utils";

describe("departed flight seat map", () => {
  beforeEach(() => installMockWebSocket());

  it("becomes read-only after the departure resync event", async () => {
    let departed = false;
    const flight = {
      id: "f1",
      origin: "BOG",
      destination: "MDE",
      departure_at: "2026-12-13T06:00:00Z",
      price: 189000,
      status: "SCHEDULED",
      seat_rows: 1,
      seat_cols: "AB",
    };
    const seats = {
      seats: [
        { seat: "1A", state: "LOCKED", locked_until: "2026-12-13T06:07:00Z", mine: true },
        { seat: "1B", state: "AVAILABLE", locked_until: null, mine: false },
      ],
      occupancy: { available: 1, locked: 1, booked: 0, total: 2 },
      seq: 0,
    };
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    (globalThis as any).fetch = vi.fn().mockImplementation((input: string) => {
      const body = input.includes("/seats")
        ? departed
          ? {
              ...seats,
              seats: seats.seats.map((seat) => ({ ...seat, state: "AVAILABLE", mine: false })),
              occupancy: { available: 2, locked: 0, booked: 0, total: 2 },
            }
          : seats
        : { ...flight, status: departed ? "DEPARTED" : "SCHEDULED" };
      return Promise.resolve({ ok: true, status: 200, json: async () => body });
    });

    render(
      <QueryClientProvider client={makeQueryClient()}>
        <MemoryRouter initialEntries={["/flights/f1"]}>
          <ToastProvider>
            <Routes>
              <Route path="/flights/:id" element={<SeatMapPage />} />
            </Routes>
          </ToastProvider>
        </MemoryRouter>
      </QueryClientProvider>,
    );

    expect(await screen.findByRole("button", { name: /asiento 1a, seleccionado por ti/i })).toBeEnabled();
    expect(screen.getByRole("button", { name: /continuar al pago/i })).toBeEnabled();
    await waitFor(() => expect(MockWebSocket.instances).toHaveLength(1));
    await waitFor(() => expect(MockWebSocket.instances[0].readyState).toBe(1));

    departed = true;
    MockWebSocket.instances[0].emit({
      type: "flight.resync",
      flight_id: "f1",
      seq: 1,
      payload: { reason: "departed" },
    });

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Este vuelo ya salió. No es posible reservar.",
    );
    expect(screen.getByRole("button", { name: /asiento 1a, no disponible/i })).toBeDisabled();
    expect(screen.getByRole("button", { name: /asiento 1b, no disponible/i })).toBeDisabled();
    expect(screen.getByRole("button", { name: "No disponible" })).toBeDisabled();
    expect(screen.getByRole("link", { name: /ver ocupación del vuelo/i })).toBeInTheDocument();
  });
});
