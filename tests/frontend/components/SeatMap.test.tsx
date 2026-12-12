import { screen, waitFor } from "@testing-library/react";
import { installMockWebSocket, makeQueryClient, MockWebSocket, renderWithProviders } from "../test-utils";
import { SeatMap } from "@/features/seats/SeatMap";
import { seatMapQueryKey } from "@/features/seats/useSeatMap";
import type { Flight, SeatMapDto } from "@/lib/api";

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

function snapshot(): SeatMapDto {
  return {
    seats: [
      { seat: "1A", state: "AVAILABLE", locked_until: null, mine: false },
      { seat: "1B", state: "AVAILABLE", locked_until: null, mine: false },
      { seat: "1C", state: "AVAILABLE", locked_until: null, mine: false },
      { seat: "2A", state: "AVAILABLE", locked_until: null, mine: false },
      { seat: "2B", state: "AVAILABLE", locked_until: null, mine: false },
      { seat: "2C", state: "AVAILABLE", locked_until: null, mine: false },
    ],
    occupancy: { available: 6, locked: 0, booked: 0, total: 6 },
    seq: 0,
  };
}

function renderSeatMap(onSeatClick = () => undefined, mapFlight = flight) {
  const client = makeQueryClient();
  client.setQueryData(seatMapQueryKey("f1"), snapshot());
  // useSeatMap must not refetch over our seeded cache.
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (globalThis as any).fetch = vi.fn().mockResolvedValue({ ok: true, status: 200, json: async () => snapshot() });
  const utils = renderWithProviders(<SeatMap flight={mapFlight} onSeatClick={onSeatClick} />, { client });
  return { ...utils, client };
}

describe("SeatMap", () => {
  beforeEach(() => installMockWebSocket());

  it("renders a button per seat and calls onSeatClick", () => {
    const onSeatClick = vi.fn();
    renderSeatMap(onSeatClick);
    screen.getByRole("button", { name: /asiento 1a, disponible/i }).click();
    expect(onSeatClick).toHaveBeenCalledWith("1A");
  });

  it("disables all seats when the flight has departed", () => {
    const onSeatClick = vi.fn();
    renderSeatMap(onSeatClick, { ...flight, status: "DEPARTED" });

    const seat = screen.getByRole("button", { name: /asiento 1a, no disponible/i });
    expect(seat).toBeDisabled();
    seat.click();
    expect(onSeatClick).not.toHaveBeenCalled();
  });

  it("disables a seat when a seat.locked delta arrives", async () => {
    renderSeatMap();
    await waitFor(() => expect(MockWebSocket.instances).toHaveLength(1));
    await waitFor(() => expect(MockWebSocket.instances[0].readyState).toBe(1));
    MockWebSocket.instances[0].emit({
      type: "seat.locked",
      flight_id: "f1",
      seq: 1,
      payload: { seat: "1B", locked_until: "2026-12-13T06:07:00Z" },
    });
    await waitFor(() => {
      expect(screen.getByRole("button", { name: /asiento 1b, bloqueado/i })).toBeDisabled();
    });
  });

  it("marks a seat booked on seat.booked", async () => {
    renderSeatMap();
    await waitFor(() => expect(MockWebSocket.instances).toHaveLength(1));
    await waitFor(() => expect(MockWebSocket.instances[0].readyState).toBe(1));
    MockWebSocket.instances[0].emit({ type: "seat.booked", flight_id: "f1", seq: 1, payload: { seat: "2A" } });
    await waitFor(() => {
      expect(screen.getByRole("button", { name: /asiento 2a, ocupado/i })).toBeDisabled();
    });
  });

  it("applies a snapshot event", async () => {
    renderSeatMap();
    await waitFor(() => expect(MockWebSocket.instances).toHaveLength(1));
    await waitFor(() => expect(MockWebSocket.instances[0].readyState).toBe(1));
    const next = snapshot();
    next.seats[0] = { seat: "1A", state: "BOOKED", locked_until: null, mine: false };
    MockWebSocket.instances[0].emit({ type: "snapshot", flight_id: "f1", seq: 5, payload: next });
    await waitFor(() => {
      expect(screen.getByRole("button", { name: /asiento 1a, ocupado/i })).toBeDisabled();
    });
  });
});
