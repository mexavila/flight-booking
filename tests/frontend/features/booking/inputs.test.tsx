import { useState, type ComponentType } from "react";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import {
  CardNumberInput,
  CvvInput,
  EmailInput,
  ExpiryInput,
  NameInput,
} from "@/features/booking/CheckoutInputs";

type FieldProps = {
  value: string;
  onChange: (value: string) => void;
  error?: string;
};

function renderField(
  Field: ComponentType<FieldProps>,
  initialValue = "",
  error?: string,
) {
  function ControlledField() {
    const [value, setValue] = useState(initialValue);
    return (
      <>
        <Field value={value} onChange={setValue} error={error} />
        <output data-testid="field-value">{value}</output>
      </>
    );
  }

  return render(<ControlledField />);
}

describe("checkout field inputs", () => {
  it("strips invalid name characters, collapses spaces, and trims on blur", async () => {
    renderField(NameInput);
    const input = screen.getByLabelText("Nombre del pasajero");

    await userEvent.type(input, "  Juan2  Pérez!  ");
    expect(input).toHaveValue(" Juan Pérez ");
    await userEvent.tab();

    expect(input).toHaveValue("Juan Pérez");
  });

  it("normalizes email casing and whitespace on blur", async () => {
    renderField(EmailInput);
    const input = screen.getByLabelText("Correo");

    await userEvent.type(input, " Ana@EXAMPLE.COM ");
    await userEvent.tab();

    expect(input).toHaveValue("ana@example.com");
    expect(input).toHaveAttribute("inputMode", "email");
    expect(input).toHaveAttribute("autoComplete", "email");
  });

  it("formats a card number and ignores characters and digits past the limit", async () => {
    renderField(CardNumberInput);
    const input = screen.getByLabelText("Número de tarjeta");

    await userEvent.type(input, "4242abcd424242424242424242");

    expect(input).toHaveValue("4242 4242 4242 4242");
    expect(screen.getByTestId("field-value")).toHaveTextContent(
      "4242424242424242",
    );
    expect(input).toHaveAttribute("inputMode", "numeric");
    expect(input).toHaveAttribute("autoComplete", "cc-number");
  });

  it("keeps the caret in the edited position within a card number", async () => {
    renderField(CardNumberInput, "4242424242424242");
    const input = screen.getByLabelText("Número de tarjeta") as HTMLInputElement;

    await userEvent.click(input);
    input.setSelectionRange(2, 2);
    await userEvent.keyboard("9");

    expect(input).toHaveValue("4294 2424 2424 2424");
    expect(input.selectionStart).toBe(3);
  });

  it("deletes a card digit when backspacing across a grouping space", async () => {
    renderField(CardNumberInput, "4242424242424242");
    const input = screen.getByLabelText("Número de tarjeta") as HTMLInputElement;

    await userEvent.click(input);
    input.setSelectionRange(5, 5);
    await userEvent.keyboard("{Backspace}");

    expect(input).toHaveValue("4244 2424 2424 242");
    expect(screen.getByTestId("field-value")).toHaveTextContent(
      "424424242424242",
    );
  });

  it("auto-formats expiry input and supports a pasted four-digit year", async () => {
    renderField(ExpiryInput);
    const input = screen.getByLabelText("Vencimiento (MM/YY)");

    await userEvent.type(input, "5");
    expect(input).toHaveValue("05/");

    await userEvent.clear(input);
    await userEvent.type(input, "1226");
    expect(input).toHaveValue("12/26");

    await userEvent.clear(input);
    await userEvent.paste("12/2030");
    expect(input).toHaveValue("12/30");
    expect(input).toHaveAttribute("autoComplete", "cc-exp");
  });

  it("removes the previous expiry digit when backspacing over the slash", async () => {
    renderField(ExpiryInput, "12/");
    const input = screen.getByLabelText("Vencimiento (MM/YY)") as HTMLInputElement;

    await userEvent.click(input);
    input.setSelectionRange(3, 3);
    await userEvent.keyboard("{Backspace}");

    expect(input).toHaveValue("1");
  });

  it("sanitizes and masks CVV input while allowing up to four digits", async () => {
    renderField(CvvInput);
    const input = screen.getByLabelText("CVV");

    await userEvent.type(input, "12ab3456");

    expect(input).toHaveValue("1234");
    expect(input).toHaveAttribute("type", "password");
    expect(input).toHaveAttribute("autoComplete", "cc-csc");
  });

  it("connects an input to its accessible error message", () => {
    renderField(NameInput, "", "Usa solo letras (mínimo 2).");
    const input = screen.getByLabelText("Nombre del pasajero");

    expect(input).toHaveAttribute("aria-invalid", "true");
    expect(input).toHaveAttribute("aria-describedby", "name-error");
    expect(screen.getByRole("alert")).toHaveTextContent(
      "Usa solo letras (mínimo 2).",
    );
  });
});
