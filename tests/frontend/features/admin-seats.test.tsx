import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { installMockWebSocket, makeQueryClient, MockWebSocket, renderWithProviders } from "../test-utils";
import { AdminSeatManager } from "@/features/admin/AdminSeatManager";
import { seatMapQueryKey } from "@/features/seats/useSeatMap";
import { occupancyQueryKey } from "@/features/dashboard/useOccupancy";
import { setAdminToken } from "@/lib/adminApi";
import type { SeatMapDto } from "@/lib/api";

const SEAT_MAP: SeatMapDto = {
  seats: [
    { seat: "1A", state: "AVAILABLE", locked_until: null, mine: false },
    { seat: "1B", state: "AVAILABLE", locked_until: null, mine: false },
    { seat: "1C", state: "BOOKED", locked_until: null, mine: false },
  ],
  occupancy: { available: 2, locked: 0, booked: 1, total: 3 },
  seq: 0,
};

const OCC = { available: 2, locked: 0, booked: 1, total: 3 };

function setup() {
  setAdminToken("admin-dev-token");
  const client = makeQueryClient();
  client.setQueryData(seatMapQueryKey("f1"), SEAT_MAP);
  client.setQueryData(occupancyQueryKey("f1"), OCC);
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const fetchMock = vi.fn().mockImplementation((url: string) => {
    const path = String(url).split("?")[0];
    let body: unknown = { requested: 1, applied: ["1A"], skipped: [] };
    if (path.endsWith("/seats")) body = SEAT_MAP;
    else if (path.endsWith("/occupancy")) body = OCC;
    return Promise.resolve({ ok: true, status: 200, json: async () => body });
  });
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (globalThis as any).fetch = fetchMock;
  renderWithProviders(<AdminSeatManager flightId="f1" />, { client });
  return { client, fetchMock };
}

function lastCall(fetchMock: ReturnType<typeof vi.fn>, fragment: string) {
  const call = fetchMock.mock.calls.find(([u]) => String(u).includes(fragment));
  const [url, init] = (call ?? ["", {}]) as [string, RequestInit];
  return { url, init };
}

describe("AdminSeatManager", () => {
  beforeEach(() => installMockWebSocket());
  afterEach(() => MockWebSocket.reset());

  it("renders the seat grid and the occupancy strip", () => {
    setup();
    expect(screen.getByRole("group", { name: /mapa de asientos \(admin\)/i })).toBeInTheDocument();
    expect(screen.getByTestId("stat-booked")).toHaveTextContent("1");
  });

  it("books the selected seats", async () => {
    const { fetchMock } = setup();
    await userEvent.click(screen.getByRole("button", { name: /asiento 1a, disponible/i }));
    await userEvent.click(screen.getByRole("button", { name: /aplicar \(1\)/i }));
    await waitFor(() => expect(fetchMock).toHaveBeenCalled());
    const { url, init } = lastCall(fetchMock, "/seats/book");
    expect(url).toContain("/seats/book");
    expect(JSON.parse(String(init.body))).toEqual({ seats: ["1A"] });
  });

  it("locks the selected seats when the action is Bloquear", async () => {
    const { fetchMock } = setup();
    await userEvent.selectOptions(screen.getByLabelText(/acción sobre la selección/i), "lock");
    await userEvent.click(screen.getByRole("button", { name: /asiento 1b, disponible/i }));
    await userEvent.click(screen.getByRole("button", { name: /aplicar \(1\)/i }));
    await waitFor(() => expect(fetchMock).toHaveBeenCalled());
    const { url, init } = lastCall(fetchMock, "/seats/lock");
    expect(url).toContain("/seats/lock");
    expect(JSON.parse(String(init.body))).toMatchObject({ seats: ["1B"], ttl_seconds: 60 });
  });

  it("fills 10 random seats via the quick action", async () => {
    const { fetchMock } = setup();
    await userEvent.click(screen.getByRole("button", { name: /llenar 10 aleatorios/i }));
    await waitFor(() => expect(fetchMock).toHaveBeenCalled());
    const { url, init } = lastCall(fetchMock, "/seats/book");
    expect(url).toContain("/seats/book");
    expect(JSON.parse(String(init.body))).toEqual({ count: 10, pick: "random" });
  });

  it("releases all locks", async () => {
    const { fetchMock } = setup();
    await userEvent.click(screen.getByRole("button", { name: /liberar bloqueos/i }));
    await waitFor(() => expect(fetchMock).toHaveBeenCalled());
    expect(lastCall(fetchMock, "/seats/release").url).toContain("/seats/release");
  });

  it("requires confirmation before resetting the flight", async () => {
    const { fetchMock } = setup();
    await userEvent.click(screen.getByRole("button", { name: /reiniciar vuelo/i }));
    expect(await screen.findByRole("alert")).toHaveTextContent(/borra todas las reservas/i);
    // Opening the confirm dialog must not call the destructive endpoint yet.
    expect(fetchMock.mock.calls.some(([u]) => String(u).includes("/reset"))).toBe(false);
    await userEvent.click(screen.getByRole("button", { name: /sí, reiniciar/i }));
    await waitFor(() =>
      expect(fetchMock.mock.calls.some(([u]) => String(u).includes("/reset"))).toBe(true),
    );
  });

  it("can cancel the reset", async () => {
    const { fetchMock } = setup();
    await userEvent.click(screen.getByRole("button", { name: /reiniciar vuelo/i }));
    await userEvent.click(screen.getByRole("button", { name: /^cancelar$/i }));
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
    expect(fetchMock.mock.calls.some(([u]) => String(u).includes("/reset"))).toBe(false);
  });

  it("starts a simulation", async () => {
    const { fetchMock } = setup();
    fetchMock.mockResolvedValue({
      ok: true,
      status: 200,
      json: async () => ({ running: true, mode: "mixed", interval_ms: 500 }),
    });
    await userEvent.click(screen.getByRole("button", { name: /^iniciar$/i }));
    await waitFor(() => expect(screen.getByText(/simulación en curso/i)).toBeInTheDocument());
    const { url, init } = lastCall(fetchMock, "/simulate");
    expect(url).toContain("/simulate");
    expect(JSON.parse(String(init.body))).toMatchObject({ action: "start", mode: "mixed" });
  });

  it("logs incoming realtime events", async () => {
    setup();
    const socket = MockWebSocket.instances[MockWebSocket.instances.length - 1];
    await waitFor(() => expect(socket.readyState).toBe(1));
    socket.emit({
      type: "seat.booked",
      flight_id: "f1",
      seq: 7,
      payload: { seat: "1C" },
    });
    const log = await screen.findByTestId("admin-event-log");
    expect(log).toHaveTextContent("seat.booked");
    expect(log).toHaveTextContent("1C");
    expect(log).toHaveTextContent("#7");
  });
});
