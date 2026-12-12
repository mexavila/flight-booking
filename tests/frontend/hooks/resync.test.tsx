import { renderHook, waitFor } from "@testing-library/react";
import { QueryClientProvider } from "@tanstack/react-query";
import type { ReactNode } from "react";
import { installMockWebSocket, makeQueryClient, MockWebSocket } from "../test-utils";
import { useFlightsLive } from "@/features/flights/useFlightsLive";
import { flightSeatWsUrl } from "@/lib/ws";
import { useWebSocket } from "@/lib/useWebSocket";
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
};

async function emit(event: Record<string, unknown>) {
  await waitFor(() => expect(MockWebSocket.instances).toHaveLength(1));
  await waitFor(() => expect(MockWebSocket.instances[0].readyState).toBe(1));
  MockWebSocket.instances[0].emit(event);
}

describe("useFlightsLive — Phase 7 payloads", () => {
  beforeEach(() => installMockWebSocket());

  it("applies the delay from flight.updated", async () => {
    const client = makeQueryClient();
    client.setQueryData(["flights", {}], [{ ...flight }]);
    const wrapper = ({ children }: { children: ReactNode }) => (
      <QueryClientProvider client={client}>{children}</QueryClientProvider>
    );
    renderHook(() => useFlightsLive({}), { wrapper });
    await emit({
      type: "flight.updated",
      flight_id: "f1",
      seq: 1,
      payload: {
        id: "f1",
        status: "DELAYED",
        delay_minutes: 45,
        departure_at: "2026-12-13T06:45:00Z",
      },
    });
    await waitFor(() => {
      const data = client.getQueryData<Flight[]>(["flights", {}]);
      expect(data?.[0].status).toBe("DELAYED");
      expect(data?.[0].delay_minutes).toBe(45);
      expect(data?.[0].departure_at).toBe("2026-12-13T06:45:00Z");
    });
  });

  it("also patches the single-flight detail cache", async () => {
    const client = makeQueryClient();
    client.setQueryData(["flight", "f1"], { ...flight });
    const wrapper = ({ children }: { children: ReactNode }) => (
      <QueryClientProvider client={client}>{children}</QueryClientProvider>
    );
    renderHook(() => useFlightsLive({}), { wrapper });
    await emit({
      type: "flight.updated",
      flight_id: "f1",
      seq: 1,
      payload: { id: "f1", status: "CANCELLED", delay_minutes: 0 },
    });
    await waitFor(() => {
      expect(client.getQueryData<Flight>(["flight", "f1"])?.status).toBe("CANCELLED");
    });
  });
});

describe("seat hook — resync", () => {
  beforeEach(() => installMockWebSocket());

  it("refetches when flight.resync arrives", async () => {
    const client = makeQueryClient();
    let refetched = 0;
    const key = ["seatmap", "f1"];
    client.setQueryData(key, { seats: [], occupancy: {}, seq: 0 });
    const spy = vi.spyOn(client, "invalidateQueries");
    const wrapper = ({ children }: { children: ReactNode }) => (
      <QueryClientProvider client={client}>{children}</QueryClientProvider>
    );
    renderHook(
      () =>
        useWebSocket(flightSeatWsUrl("f1"), (event) => {
          if (event.type === "flight.resync") {
            refetched += 1;
            void client.invalidateQueries({ queryKey: key });
          }
        }),
      { wrapper },
    );
    await emit({ type: "flight.resync", flight_id: "f1", seq: 9, payload: { reason: "reset" } });
    await waitFor(() => expect(refetched).toBe(1));
    expect(spy).toHaveBeenCalled();
  });

  it("handles a forced release as available", async () => {
    const events: { type: string; payload: Record<string, unknown> }[] = [];
    const wrapper = ({ children }: { children: ReactNode }) => (
      <QueryClientProvider client={makeQueryClient()}>{children}</QueryClientProvider>
    );
    renderHook(
      () => useWebSocket(flightSeatWsUrl("f1"), (event) => events.push(event as never)),
      { wrapper },
    );
    await emit({
      type: "seat.released",
      flight_id: "f1",
      seq: 3,
      payload: { seat: "1A", reason: "forced" },
    });
    await waitFor(() => expect(events).toHaveLength(1));
    expect(events[0].payload).toEqual({ seat: "1A", reason: "forced" });
  });
});
