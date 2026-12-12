import { screen } from "@testing-library/react";
import { renderWithProviders } from "../test-utils";
import { Seat } from "@/features/seats/Seat";

describe("Seat", () => {
  it("renders available seat as enabled", () => {
    renderWithProviders(<Seat seat="1A" state="AVAILABLE" />);
    const button = screen.getByRole("button", { name: /asiento 1a, disponible/i });
    expect(button).toBeEnabled();
  });

  it("renders locked-by-others seat as disabled with clock icon", () => {
    renderWithProviders(<Seat seat="1B" state="LOCKED" />);
    const button = screen.getByRole("button", { name: /asiento 1b, bloqueado/i });
    expect(button).toBeDisabled();
    expect(button).toHaveTextContent("◷");
  });

  it("renders my selected seat as pressed", () => {
    renderWithProviders(<Seat seat="1C" state="MINE" />);
    const button = screen.getByRole("button", { name: /asiento 1c, seleccionado por ti/i });
    expect(button).toHaveAttribute("aria-pressed", "true");
    expect(button).toHaveTextContent("✓");
  });

  it("renders booked seat as disabled with cross icon", () => {
    renderWithProviders(<Seat seat="1D" state="BOOKED" />);
    const button = screen.getByRole("button", { name: /asiento 1d, ocupado/i });
    expect(button).toBeDisabled();
    expect(button).toHaveTextContent("✕");
  });

  it("renders disabled seat as disabled", () => {
    renderWithProviders(<Seat seat="1E" state="DISABLED" />);
    expect(screen.getByRole("button", { name: /asiento 1e, no disponible/i })).toBeDisabled();
  });

  it("calls onClick for an available seat", async () => {
    const onClick = vi.fn();
    renderWithProviders(<Seat seat="1A" state="AVAILABLE" onClick={onClick} />);
    screen.getByRole("button", { name: /asiento 1a, disponible/i }).click();
    expect(onClick).toHaveBeenCalledWith("1A");
  });
});
