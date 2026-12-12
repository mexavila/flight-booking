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

function installBookingFetch(
  status: number,
  body: unknown,
  bookingRequests: RequestInit[] = [],
): void {
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (globalThis as any).fetch = vi.fn().mockImplementation((input: string, init?: RequestInit) => {
    const isFlightRequest = input.includes("/api/flights/f1");
    if (!isFlightRequest) bookingRequests.push(init ?? {});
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
    const bookingRequests: RequestInit[] = [];
    installBookingFetch(201, BOOKING, bookingRequests);
    renderCheckout();
    await userEvent.click(screen.getByRole("button", { name: /confirmar y pagar/i }));
    expect(await screen.findAllByRole("alert")).not.toHaveLength(0);
    expect(screen.getByLabelText("Nombre del pasajero")).toHaveFocus();
    expect(bookingRequests).toHaveLength(0);
  });

  it("keeps checkout fields and submit action in keyboard tab order", async () => {
    installBookingFetch(201, BOOKING);
    renderCheckout();
    const focusOrder = [
      screen.getByLabelText("Nombre del pasajero"),
      screen.getByLabelText("Correo"),
      screen.getByLabelText("Número de tarjeta"),
      screen.getByLabelText("Vencimiento (MM/YY)"),
      screen.getByLabelText("CVV"),
      screen.getByRole("button", { name: /confirmar y pagar/i }),
    ];

    for (const element of focusOrder) {
      await userEvent.tab();
      expect(element).toHaveFocus();
    }
  });

  it("shows a field error after the field is blurred", async () => {
    installBookingFetch(201, BOOKING);
    renderCheckout();
    await userEvent.type(screen.getByLabelText("Nombre del pasajero"), "A");
    await userEvent.tab();

    expect(await screen.findByText("Usa solo letras (mínimo 2).")).toBeInTheDocument();
  });

  it("submits normalized passenger and payment fields using card_number", async () => {
    const bookingRequests: RequestInit[] = [];
    installBookingFetch(201, BOOKING, bookingRequests);
    renderCheckout();
    await userEvent.type(screen.getByLabelText("Nombre del pasajero"), "  Ana  María ");
    await userEvent.type(screen.getByLabelText("Correo"), " ANA@EXAMPLE.COM ");
    await userEvent.type(
      screen.getByLabelText("Número de tarjeta"),
      "4111-1111-1111-1111",
    );
    await userEvent.type(screen.getByLabelText("Vencimiento (MM/YY)"), "1230");
    await userEvent.type(screen.getByLabelText("CVV"), "123");
    await userEvent.click(screen.getByRole("button", { name: /confirmar y pagar/i }));
    await waitFor(() => expect(screen.getByTestId("booking-code")).toHaveTextContent("FB-ABC123"));

    const payload = JSON.parse(String(bookingRequests[0]?.body)) as {
      passenger: { name: string; email: string };
      payment: { card_number: string; expiry: string; cvv: string };
    };
    expect(payload).toEqual({
      flight_id: "f1",
      seats: ["1A"],
      passenger: { name: "Ana María", email: "ana@example.com" },
      payment: { card_number: "4111111111111111", expiry: "12/30", cvv: "123" },
    });
  });

  it("maps backend 422 field errors to the matching checkout input", async () => {
    installBookingFetch(422, {
      code: "VALIDATION_ERROR",
      message: "Revisa los datos del pago.",
      fields: { email: "Correo inválido enviado por la API." },
    });
    renderCheckout();
    await fillValidForm();
    await userEvent.click(screen.getByRole("button", { name: /confirmar y pagar/i }));

    const email = screen.getByLabelText("Correo");
    expect(await screen.findByText("Correo inválido enviado por la API.")).toBeInTheDocument();
    expect(email).toHaveAttribute("aria-invalid", "true");
    expect(email).toHaveAttribute("aria-describedby", "email-error");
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

  it("409 seat conflict shows the existing map return action", async () => {
    installBookingFetch(409, { code: "SEAT_BOOKED", message: "conflict" });
    renderCheckout();
    await fillValidForm();
    await userEvent.click(screen.getByRole("button", { name: /confirmar y pagar/i }));

    expect(await screen.findByRole("alert")).toHaveTextContent(
      /alguien tomó ese asiento justo antes/i,
    );
    expect(
      screen.getByRole("button", { name: /volver al mapa de asientos/i }),
    ).toBeInTheDocument();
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
