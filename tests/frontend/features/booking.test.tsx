import { QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { makeQueryClient } from "../test-utils";
import { CheckoutPage } from "@/features/booking/CheckoutPage";
import { TicketPage } from "@/features/booking/TicketPage";
import { validate } from "@/features/booking/CheckoutForm";

const BOOKING = {
  code: "FB-ABC123",
  flight_id: "f1",
  seats: ["1A"],
  passenger_name: "Ana",
  passenger_email: "ana@example.com",
  total: 189000,
  created_at: "2026-12-13T04:30:00Z",
};

const FLIGHT = {
  id: "f1",
  origin: "BOG",
  destination: "MDE",
  departure_at: "2026-12-13T06:00:00Z",
  price: 189000,
  status: "SCHEDULED",
  seat_rows: 30,
  seat_cols: "ABCDEF",
};

function installBookingFetch(status: number, body: unknown): void {
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (globalThis as any).fetch = vi.fn().mockImplementation((input: string) => {
    const isFlightRequest = input.includes("/api/flights/f1");
    const responseBody = isFlightRequest ? FLIGHT : body;
    return Promise.resolve({
      ok: isFlightRequest || status < 400,
      status: isFlightRequest ? 200 : status,
      json: async () => responseBody,
    });
  });
}

function renderCheckout(seats: string[] = ["1A"]) {
  const client = makeQueryClient();
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={[{ pathname: "/checkout", state: { flightId: "f1", seats } }]}>
        <Routes>
          <Route path="/checkout" element={<CheckoutPage />} />
          <Route path="/ticket/:code" element={<TicketPage />} />
          <Route path="/flights/:id" element={<p>mapa de asientos</p>} />
          <Route path="/" element={<p>buscador de vuelos</p>} />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

async function fillValidForm() {
  await userEvent.type(screen.getByLabelText(/nombre del pasajero/i), "Ana");
  await userEvent.type(screen.getByLabelText(/correo/i), "ana@example.com");
  await userEvent.type(screen.getByLabelText(/número de tarjeta/i), "4111111111111111");
  await userEvent.type(screen.getByLabelText(/vencimiento/i), "12/30");
  await userEvent.type(screen.getByLabelText(/cvv/i), "123");
}

describe("checkout", () => {
  it("shows the empty-state without seats", () => {
    renderCheckout([]);
    expect(screen.getByText(/no hay asientos seleccionados/i)).toBeInTheDocument();
  });

  it("validate() flags every invalid field", () => {
    const errors = validate({ name: "A", email: "bad", number: "123", expiry: "x", cvv: "1" });
    expect(Object.keys(errors).sort()).toEqual(["cvv", "email", "expiry", "name", "number"]);
  });

  it("rejects passenger names containing digits or symbols", () => {
    const errors = validate({
      name: "Juan2",
      email: "ana@example.com",
      number: "4111111111111111",
      expiry: "12/30",
      cvv: "123",
    });

    expect(errors.name).toBe("Usa solo letras (mínimo 2).");
  });

  it("blocks submit and shows errors when the form is empty", async () => {
    installBookingFetch(201, BOOKING);
    renderCheckout();
    await userEvent.click(screen.getByRole("button", { name: /confirmar y pagar/i }));
    expect(await screen.findAllByRole("alert")).not.toHaveLength(0);
  });

  it("successful payment navigates to the ticket", async () => {
    installBookingFetch(201, BOOKING);
    renderCheckout();
    await fillValidForm();
    await userEvent.click(screen.getByRole("button", { name: /confirmar y pagar/i }));
    await waitFor(() => expect(screen.getByTestId("booking-code")).toHaveTextContent("FB-ABC123"));
    expect(screen.getByText(/12.*dic.*2026/i)).toBeInTheDocument();
  });

  it("410 shows an expired message and a way back", async () => {
    installBookingFetch(410, { code: "LOCK_EXPIRED", message: "expired" });
    renderCheckout();
    await fillValidForm();
    await userEvent.click(screen.getByRole("button", { name: /confirmar y pagar/i }));
    expect(await screen.findByRole("alert")).toHaveTextContent(/bloqueo de asiento expiró/i);
    expect(screen.getByRole("button", { name: /volver al mapa de asientos/i })).toBeInTheDocument();
  });

  it("402 shows a declined message", async () => {
    installBookingFetch(402, { code: "PAYMENT_DECLINED", message: "declined" });
    renderCheckout();
    await fillValidForm();
    await userEvent.click(screen.getByRole("button", { name: /confirmar y pagar/i }));
    expect(await screen.findByRole("alert")).toHaveTextContent(/pago fue rechazado/i);
  });

  it("shows the departure time in Bogotá before checkout", async () => {
    installBookingFetch(201, BOOKING);
    renderCheckout();

    expect(await screen.findByText(/salida:.*13.*dic.*2026.*01:00/i)).toBeInTheDocument();
  });

  it("shows a departed-flight message and returns to search", async () => {
    installBookingFetch(409, { code: "FLIGHT_DEPARTED", message: "Este vuelo ya salió" });
    renderCheckout();
    await fillValidForm();
    await userEvent.click(screen.getByRole("button", { name: /confirmar y pagar/i }));

    expect(await screen.findByRole("alert")).toHaveTextContent(/este vuelo ya salió/i);
    await userEvent.click(screen.getByRole("button", { name: /volver al buscador/i }));
    expect(screen.getByText(/buscador de vuelos/i)).toBeInTheDocument();
  });
});
