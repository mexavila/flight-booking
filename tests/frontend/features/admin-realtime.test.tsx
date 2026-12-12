import { screen, waitFor } from "@testing-library/react";
import { useQuery } from "@tanstack/react-query";
import { installMockWebSocket, makeQueryClient, MockWebSocket, renderWithProviders } from "../test-utils";
import { FlightList } from "@/features/flights/FlightList";
import { flightsQueryKey, useFlightsLive } from "@/features/flights/useFlightsLive";
import type { Flight } from "@/lib/api";

const base: Flight = {
  id: "f1",
  origin: "BOG",
  destination: "MDE",
  departure_at: "2026-12-13T06:00:00Z",
  price: 189000,
  status: "SCHEDULED",
  seat_rows: 2,
  seat_cols: "ABC",
};

function setup() {
  const client = makeQueryClient();
  client.setQueryData(flightsQueryKey({}), [{ ...base }]);
  function Harness() {
    useFlightsLive({});
    const query = useQuery<Flight[]>({
      queryKey: flightsQueryKey({}),
      queryFn: async () => [{ ...base }],
    });
    return <FlightList flights={query.data} isLoading={false} isError={false} />;
  }
  renderWithProviders(<Harness />, { client });
  return client;
}

async function emit(payload: Record<string, unknown>) {
  await waitFor(() => expect(MockWebSocket.instances).toHaveLength(1));
  await waitFor(() => expect(MockWebSocket.instances[0].readyState).toBe(1));
  MockWebSocket.instances[0].emit({ type: "flight.updated", flight_id: "f1", seq: 1, payload });
}

describe("public list reflects admin changes without reloading", () => {
  beforeEach(() => installMockWebSocket());

  it("shows the CANCELLED badge", async () => {
    setup();
    await emit({ id: "f1", status: "CANCELLED", delay_minutes: 0 });
    expect(await screen.findByText(/cancelado/i)).toBeInTheDocument();
  });

  it("shows the DELAYED badge with +minutes", async () => {
    setup();
    await emit({ id: "f1", status: "DELAYED", delay_minutes: 45 });
    expect(await screen.findByText(/retrasado/i)).toBeInTheDocument();
    expect(await screen.findByText(/\+45 min/i)).toBeInTheDocument();
  });

  it("shows SOLD_OUT", async () => {
    setup();
    await emit({ id: "f1", status: "SOLD_OUT", delay_minutes: 0 });
    expect(await screen.findByText(/agotado/i)).toBeInTheDocument();
  });
});
