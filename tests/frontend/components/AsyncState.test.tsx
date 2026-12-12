import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { renderWithProviders } from "../test-utils";
import { AsyncState } from "@/components/AsyncState";
import { FlightList } from "@/features/flights/FlightList";

describe("AsyncState", () => {
  it("shows a loading state", () => {
    renderWithProviders(<AsyncState isLoading isError={false} />);
    expect(screen.getByText(/cargando/i)).toBeInTheDocument();
  });

  it("shows an error with a retry action", async () => {
    const onRetry = vi.fn();
    renderWithProviders(<AsyncState isLoading={false} isError onRetry={onRetry} />);
    expect(screen.getByRole("alert")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: /reintentar/i }));
    expect(onRetry).toHaveBeenCalled();
  });

  it("shows the empty state", () => {
    renderWithProviders(<AsyncState isLoading={false} isError={false} isEmpty emptyMessage="Vacío" />);
    expect(screen.getByText("Vacío")).toBeInTheDocument();
  });
});

describe("FlightList resilience", () => {
  it("renders a retry button on error", async () => {
    const onRetry = vi.fn();
    renderWithProviders(<FlightList flights={undefined} isLoading={false} isError onRetry={onRetry} />);
    await userEvent.click(screen.getByRole("button", { name: /reintentar/i }));
    expect(onRetry).toHaveBeenCalled();
  });
});
