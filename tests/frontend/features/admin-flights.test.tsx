import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { installMockWebSocket, makeQueryClient, MockWebSocket, renderWithProviders } from "../test-utils";
import { AdminFlightsPanel } from "@/features/admin/AdminFlightsPanel";
import { setAdminToken } from "@/lib/adminApi";
import type { Flight } from "@/lib/api";

const flight: Flight = {
  id: "f1",
  origin: "BOG",
  destination: "MDE",
  departure_at: "2026-12-13T06:00:00Z",
  price: 189000,
  status: "SCHEDULED",
  seat_rows: 2,
  seat_cols: "ABC",
  delay_minutes: 0,
};

function setup() {
  setAdminToken("admin-dev-token");
  const client = makeQueryClient();
  client.setQueryData(["flights", {}], [{ ...flight }]);
  // GET /api/flights returns the list; admin actions return a small result object.
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const fetchMock = vi.fn().mockImplementation((url: string) => {
    const body = url.split("?")[0].endsWith("/api/flights") ? [{ ...flight }] : {};
    return Promise.resolve({ ok: true, status: 200, json: async () => body });
  });
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (globalThis as any).fetch = fetchMock;
  renderWithProviders(<AdminFlightsPanel />, { client });
  return { client, fetchMock };
}

describe("AdminFlightsPanel", () => {
  beforeEach(() => installMockWebSocket());

  it("lists flights and links to the seat manager", () => {
    setup();
    expect(screen.getByText(/vuelos \(1\)/i)).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /gestionar asientos/i })).toHaveAttribute(
      "href",
      "/admin/flights/f1",
    );
  });

  it("PATCHes the status with the token header", async () => {
    const { fetchMock } = setup();
    await userEvent.selectOptions(screen.getByLabelText(/estado de bog-mde/i), "CANCELLED");
    await waitFor(() =>
      expect(fetchMock.mock.calls.some(([u]) => String(u).includes("/status"))).toBe(true),
    );
    const [, init] = fetchMock.mock.calls.find(([u]) => String(u).includes("/status")) as [
      string,
      RequestInit,
    ];
    expect(init.method).toBe("PATCH");
    expect((init.headers as Record<string, string>)["X-Admin-Token"]).toBe("admin-dev-token");
    expect(JSON.parse(String(init.body))).toEqual({ status: "CANCELLED", delay_minutes: 0 });
  });

  it("sends delay_minutes for DELAYED", async () => {
    const { fetchMock } = setup();
    await userEvent.clear(screen.getByLabelText(/minutos de retraso/i));
    await userEvent.type(screen.getByLabelText(/minutos de retraso/i), "45");
    await userEvent.selectOptions(screen.getByLabelText(/estado de bog-mde/i), "DELAYED");
    await waitFor(() =>
      expect(fetchMock.mock.calls.some(([u]) => String(u).includes("/status"))).toBe(true),
    );
    const [, init] = fetchMock.mock.calls.find(([u]) => String(u).includes("/status")) as [
      string,
      RequestInit,
    ];
    expect(JSON.parse(String(init.body))).toEqual({ status: "DELAYED", delay_minutes: 45 });
  });

  it("reschedules a flight from an admin departure button", async () => {
    const { fetchMock } = setup();
    await userEvent.click(screen.getByRole("button", { name: "Salir en 1 min" }));

    await waitFor(() =>
      expect(fetchMock.mock.calls.some(([url]) => String(url).includes("/reschedule"))).toBe(true),
    );
    const [url, init] = fetchMock.mock.calls.find(([value]) =>
      String(value).includes("/reschedule"),
    ) as [string, RequestInit];
    expect(url).toContain("/api/admin/flights/f1/reschedule");
    expect(init.method).toBe("POST");
    expect((init.headers as Record<string, string>)["X-Admin-Token"]).toBe("admin-dev-token");
    expect(JSON.parse(String(init.body))).toEqual({ minutes_from_now: 1 });
  });

  it("updates the row from a flight.updated event without reloading", async () => {
    const { client } = setup();
    await waitFor(() => expect(MockWebSocket.instances).toHaveLength(1));
    await waitFor(() => expect(MockWebSocket.instances[0].readyState).toBe(1));
    MockWebSocket.instances[0].emit({
      type: "flight.updated",
      flight_id: "f1",
      seq: 1,
      payload: { id: "f1", status: "DELAYED", delay_minutes: 45 },
    });
    await waitFor(() => {
      const data = client.getQueryData<Flight[]>(["flights", {}]);
      expect(data?.[0].status).toBe("DELAYED");
    });
    expect(await screen.findByText("+45 min")).toBeInTheDocument();
  });
});
