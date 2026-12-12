import { screen } from "@testing-library/react";
import { installMockWebSocket, mockFetchOnce, renderWithProviders } from "../test-utils";
import { App } from "@/App";

describe("App", () => {
  beforeEach(() => {
    installMockWebSocket();
    mockFetchOnce([]);
  });

  it("renders the search page and header at /", () => {
    renderWithProviders(<App />, { route: "/" });
    expect(screen.getByRole("heading", { name: /buscar vuelos/i })).toBeInTheDocument();
    expect(screen.getByText(/vuelos en vivo/i)).toBeInTheDocument();
  });

  it("renders the seat map placeholder for /flights/:id", () => {
    renderWithProviders(<App />, { route: "/flights/f1" });
    expect(screen.getByRole("heading", { name: /mapa de asientos/i })).toBeInTheDocument();
  });
});
