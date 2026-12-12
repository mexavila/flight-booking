import { renderHook, waitFor } from "@testing-library/react";
import { QueryClientProvider } from "@tanstack/react-query";
import type { ReactNode } from "react";
import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { renderWithProviders, installMockWebSocket, MockWebSocket, mockFetchOnce, makeQueryClient } from "../test-utils";
import { SearchForm } from "@/features/flights/SearchForm";
import { FlightList } from "@/features/flights/FlightList";
import { useFlightsLive } from "@/features/flights/useFlightsLive";
import type { Flight } from "@/lib/api";

const flight: Flight = {
  id: "f1",
  origin: "BOG",
  destination: "MDE",
  departure_at: "2026-12-13T06:00:00Z",
  price: 189000,
  status: "SCHEDULED",
  seat_rows: 30,
  seat_cols: "ABCDEF",
};

describe("flights feature", () => {
  beforeEach(() => {
    installMockWebSocket();
    mockFetchOnce([flight]);
  });

  it("SearchForm emits the selected filters", async () => {
    const onSearch = vi.fn();
    renderWithProviders(<SearchForm onSearch={onSearch} />);
    await userEvent.selectOptions(screen.getByLabelText(/destino/i), "MDE");
    await userEvent.click(screen.getByRole("button", { name: /buscar vuelos/i }));
    expect(onSearch).toHaveBeenCalledWith(expect.objectContaining({ destination: "MDE" }));
  });

  it("defaults the search date to today's date in Bogotá", () => {
    vi.useFakeTimers();
    vi.setSystemTime(new Date("2026-12-13T04:30:00Z"));
    renderWithProviders(<SearchForm onSearch={vi.fn()} />);
    expect(screen.getByLabelText(/fecha/i)).toHaveValue("2026-12-12");
    vi.useRealTimers();
  });

  it("FlightList shows empty state", () => {
    renderWithProviders(<FlightList flights={[]} isLoading={false} isError={false} />);
    expect(screen.getByText(/no hay vuelos/i)).toBeInTheDocument();
  });

  it("FlightCard renders a delayed badge", () => {
    renderWithProviders(<FlightList flights={[{ ...flight, status: "DELAYED" }]} isLoading={false} isError={false} />);
    expect(screen.getByText(/retrasado/i)).toBeInTheDocument();
  });

  it("shows departed flights as unavailable", () => {
    const departed = { ...flight, status: "DEPARTED" as const };
    renderWithProviders(
      <FlightList flights={[departed]} isLoading={false} isError={false} />,
    );

    expect(screen.getByText(/✈.*Ya salió/i)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /no disponible/i })).toBeDisabled();
    expect(screen.queryByRole("link", { name: /elegir asiento/i })).not.toBeInTheDocument();
  });

  it("useFlightsLive patches the cache on flight.updated", async () => {
    const client = makeQueryClient();
    client.setQueryData(["flights", {}], [{ ...flight }]);
    const wrapper = ({ children }: { children: ReactNode }) => (
      <QueryClientProvider client={client}>{children}</QueryClientProvider>
    );
    renderHook(() => useFlightsLive({}), { wrapper });
    await waitFor(() => expect(MockWebSocket.instances).toHaveLength(1));
    await waitFor(() => expect(MockWebSocket.instances[0].readyState).toBe(1));
    MockWebSocket.instances[0].emit({
      type: "flight.updated",
      flight_id: "f1",
      seq: 1,
      payload: { id: "f1", status: "CANCELLED" },
    });
    await waitFor(() => {
      const data = client.getQueryData<Flight[]>(["flights", {}]);
      expect(data?.[0]?.status).toBe("CANCELLED");
    });

  });

  it("patches the flight list to DEPARTED on flight.updated", async () => {
    const client = makeQueryClient();
    client.setQueryData(["flights", {}], [{ ...flight }]);
    const wrapper = ({ children }: { children: ReactNode }) => (
      <QueryClientProvider client={client}>{children}</QueryClientProvider>
    );
    renderHook(() => useFlightsLive({}), { wrapper });
    await waitFor(() => expect(MockWebSocket.instances).toHaveLength(1));
    await waitFor(() => expect(MockWebSocket.instances[0].readyState).toBe(1));
    MockWebSocket.instances[0].emit({
      type: "flight.updated",
      flight_id: "f1",
      seq: 1,
      payload: { id: "f1", status: "DEPARTED" },
    });

    await waitFor(() => {
      expect(client.getQueryData<Flight[]>(["flights", {}])?.[0]?.status).toBe("DEPARTED");
    });
  });
});
