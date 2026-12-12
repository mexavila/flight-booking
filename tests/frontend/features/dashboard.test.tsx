import { screen, waitFor } from "@testing-library/react";
import { makeQueryClient, installMockWebSocket, MockWebSocket, renderWithProviders } from "../test-utils";
import { OccupancyDashboard } from "@/features/dashboard/OccupancyDashboard";
import { occupancyQueryKey } from "@/features/dashboard/useOccupancy";
import type { OccupancyDto } from "@/lib/api";

const OCC: OccupancyDto = { available: 10, locked: 2, booked: 8, total: 20 };

function renderDashboard() {
  const client = makeQueryClient();
  client.setQueryData(occupancyQueryKey("f1"), OCC);
  return renderWithProviders(<OccupancyDashboard flightId="f1" />, { client });
}

describe("OccupancyDashboard", () => {
  beforeEach(() => {
    installMockWebSocket();
    // Each test owns its fetch mock; a previous test's mock must not leak in.
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    (globalThis as any).fetch = vi.fn().mockResolvedValue({
      ok: true,
      status: 200,
      json: async () => OCC,
    });
  });

  it("renders the counters", async () => {
    renderDashboard();
    expect(await screen.findByTestId("stat-available")).toHaveTextContent("10");
    expect(screen.getByTestId("stat-locked")).toHaveTextContent("2");
    expect(screen.getByTestId("stat-booked")).toHaveTextContent("8");
    expect(screen.getByTestId("stat-total")).toHaveTextContent("20");
  });

  it("updates counters on a flight.occupancy event", async () => {
    renderDashboard();
    await screen.findByTestId("stat-booked");
    await waitFor(() => expect(MockWebSocket.instances).toHaveLength(1));
    await waitFor(() => expect(MockWebSocket.instances[0].readyState).toBe(1));
    MockWebSocket.instances[0].emit({
      type: "flight.occupancy",
      flight_id: "f1",
      seq: 5,
      payload: { available: 6, locked: 3, booked: 11, total: 20 },
    });
    await waitFor(() => expect(screen.getByTestId("stat-booked")).toHaveTextContent("11"));
    expect(screen.getByTestId("stat-available")).toHaveTextContent("6");
  });

  it("updates counters from a snapshot event", async () => {
    renderDashboard();
    await screen.findByTestId("stat-booked");
    await waitFor(() => expect(MockWebSocket.instances).toHaveLength(1));
    await waitFor(() => expect(MockWebSocket.instances[0].readyState).toBe(1));
    MockWebSocket.instances[0].emit({
      type: "snapshot",
      flight_id: "f1",
      seq: 1,
      payload: { occupancy: { available: 9, locked: 1, booked: 10, total: 20 } },
    });
    await waitFor(() => expect(screen.getByTestId("stat-booked")).toHaveTextContent("10"));
  });

  it("renders an error state when the query fails", async () => {
    const client = makeQueryClient();
    client.setQueryData(occupancyQueryKey("f1"), undefined);
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    (globalThis as any).fetch = vi.fn().mockResolvedValue({ ok: false, status: 500, json: async () => ({}) });
    renderWithProviders(<OccupancyDashboard flightId="f1" />, { client });
    expect(await screen.findByText(/no se pudo cargar la ocupación/i)).toBeInTheDocument();
  });
});
