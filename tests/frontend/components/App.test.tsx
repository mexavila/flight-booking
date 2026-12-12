import { screen } from "@testing-library/react";
import { installMockWebSocket, renderWithProviders } from "../test-utils";
import { App } from "@/App";

const flight = {
  id: "f1",
  origin: "BOG",
  destination: "MDE",
  departure_at: "2026-12-13T06:00:00Z",
  price: 189000,
  status: "SCHEDULED",
  seat_rows: 2,
  seat_cols: "ABC",
};

const seatMap = {
  seats: [
    { seat: "1A", state: "AVAILABLE", locked_until: null, mine: false },
    { seat: "1B", state: "AVAILABLE", locked_until: null, mine: false },
  ],
  occupancy: { available: 2, locked: 0, booked: 0, total: 2 },
  seq: 0,
};

function routeFetch(): void {
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (globalThis as any).fetch = vi.fn().mockImplementation((url: string) => {
    const body = url.includes("/seats") ? seatMap : url.match(/\/api\/flights\/[^?]+$/) ? flight : [flight];
    return Promise.resolve({ ok: true, status: 200, json: async () => body });
  });
}

describe("App", () => {
  beforeEach(() => {
    installMockWebSocket();
    routeFetch();
  });

  it("renders the search page and header at /", () => {
    renderWithProviders(<App />, { route: "/" });
    expect(screen.getByRole("heading", { name: /buscar vuelos/i })).toBeInTheDocument();
    expect(screen.getByText(/vuelos en vivo/i)).toBeInTheDocument();
  });

  it("renders the seat map page for /flights/:id", async () => {
    renderWithProviders(<App />, { route: "/flights/f1" });
    expect(await screen.findByRole("group", { name: /mapa de asientos/i })).toBeInTheDocument();
  });
});
