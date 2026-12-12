import { useLayoutEffect, useRef } from "react";
import { Input } from "@/components/Input";
import { formatCardNumber, formatExpiry } from "@/features/booking/format";
import {
  normalizeEmail,
  sanitizeCvv,
  sanitizeName,
} from "@/features/booking/validation";

type CheckoutInputProps = {
  value: string;
  onChange: (value: string) => void;
  error?: string;
};

type CheckoutInputWithBlurProps = CheckoutInputProps & {
  onBlur?: () => void;
};

function inputAccessibility(id: string, error?: string) {
  return {
    "aria-invalid": Boolean(error),
    "aria-describedby": error ? `${id}-error` : undefined,
  };
}

function InputError({ id, error }: { id: string; error?: string }) {
  if (!error) return null;
  return (
    <p id={`${id}-error`} role="alert" className="text-sm text-danger">
      {error}
    </p>
  );
}

export function NameInput({
  value,
  onChange,
  onBlur,
  error,
}: CheckoutInputWithBlurProps) {
  return (
    <>
      <Input
        id="name"
        label="Nombre del pasajero"
        type="text"
        autoComplete="name"
        maxLength={60}
        value={value}
        onChange={(event) => onChange(sanitizeName(event.currentTarget.value))}
        onBlur={() => {
          onChange(sanitizeName(value).trim());
          onBlur?.();
        }}
        {...inputAccessibility("name", error)}
      />
      <InputError id="name" error={error} />
    </>
  );
}

export function EmailInput({
  value,
  onChange,
  onBlur,
  error,
}: CheckoutInputWithBlurProps) {
  return (
    <>
      <Input
        id="email"
        label="Correo"
        type="email"
        inputMode="email"
        autoComplete="email"
        maxLength={254}
        value={value}
        onChange={(event) => onChange(event.currentTarget.value)}
        onBlur={() => {
          onChange(normalizeEmail(value));
          onBlur?.();
        }}
        {...inputAccessibility("email", error)}
      />
      <InputError id="email" error={error} />
    </>
  );
}

function positionAfterDigits(value: string, digitCount: number): number {
  if (digitCount <= 0) return 0;
  let seen = 0;
  for (let index = 0; index < value.length; index += 1) {
    if (/\d/.test(value[index])) {
      seen += 1;
      if (seen === digitCount) {
        return value[index + 1] === "/" ? index + 2 : index + 1;
      }
    }
  }
  return value.length;
}

export function CardNumberInput({
  value,
  onChange,
  onBlur,
  error,
}: CheckoutInputWithBlurProps) {
  const inputRef = useRef<HTMLInputElement>(null);
  const pendingCaret = useRef<number | null>(null);
  const displayValue = formatCardNumber(value);

  useLayoutEffect(() => {
    if (pendingCaret.current === null) return;
    inputRef.current?.setSelectionRange(pendingCaret.current, pendingCaret.current);
    pendingCaret.current = null;
  }, [displayValue]);

  return (
    <>
      <Input
        ref={inputRef}
        id="number"
        label="Número de tarjeta"
        type="text"
        inputMode="numeric"
        autoComplete="cc-number"
        maxLength={20}
        value={displayValue}
        onChange={(event) => {
          const inputValue = event.currentTarget.value;
          const caret = event.currentTarget.selectionStart ?? inputValue.length;
          const previousDigits = value.replace(/\D/g, "").slice(0, 16);
          let digits = inputValue.replace(/\D/g, "").slice(0, 16);
          let digitsBeforeCaret = inputValue
            .slice(0, caret)
            .replace(/\D/g, "").length;

          if (
            digits === previousDigits &&
            inputValue.length < displayValue.length &&
            displayValue[caret] === " "
          ) {
            const removedDigit = digitsBeforeCaret - 1;
            if (removedDigit >= 0) {
              digits = digits.slice(0, removedDigit) + digits.slice(removedDigit + 1);
              digitsBeforeCaret = removedDigit;
            }
          }

          pendingCaret.current = positionAfterDigits(
            formatCardNumber(digits),
            Math.min(digitsBeforeCaret, digits.length),
          );
          onChange(digits);
        }}
        onBlur={onBlur}
        {...inputAccessibility("number", error)}
      />
      <InputError id="number" error={error} />
    </>
  );
}

export function ExpiryInput({
  value,
  onChange,
  onBlur,
  error,
}: CheckoutInputWithBlurProps) {
  const inputRef = useRef<HTMLInputElement>(null);
  const pendingCaret = useRef<number | null>(null);

  useLayoutEffect(() => {
    if (pendingCaret.current === null) return;
    inputRef.current?.setSelectionRange(pendingCaret.current, pendingCaret.current);
    pendingCaret.current = null;
  }, [value]);

  return (
    <>
      <Input
        ref={inputRef}
        id="expiry"
        label="Vencimiento (MM/YY)"
        type="text"
        inputMode="numeric"
        autoComplete="cc-exp"
        maxLength={7}
        value={value}
        onChange={(event) => {
          const nextValue = event.currentTarget.value;
          const caret = event.currentTarget.selectionStart ?? nextValue.length;
          const digitsBeforeCaret = nextValue
            .slice(0, caret)
            .replace(/\D/g, "").length;
          const formattedValue = formatExpiry(value, nextValue);
          const autoPrefixedSingleDigit =
            nextValue.replace(/\D/g, "").length === 1 &&
            /^0\d\/$/.test(formattedValue);
          pendingCaret.current = autoPrefixedSingleDigit
            ? formattedValue.length
            : positionAfterDigits(
                formattedValue,
                Math.min(
                  digitsBeforeCaret,
                  formattedValue.replace(/\D/g, "").length,
                ),
              );
          onChange(formattedValue);
        }}
        onBlur={onBlur}
        {...inputAccessibility("expiry", error)}
      />
      <InputError id="expiry" error={error} />
    </>
  );
}

export function CvvInput({
  value,
  onChange,
  onBlur,
  error,
}: CheckoutInputWithBlurProps) {
  return (
    <>
      <Input
        id="cvv"
        label="CVV"
        type="password"
        inputMode="numeric"
        autoComplete="cc-csc"
        maxLength={4}
        value={value}
        onChange={(event) => onChange(sanitizeCvv(event.currentTarget.value))}
        onBlur={onBlur}
        {...inputAccessibility("cvv", error)}
      />
      <InputError id="cvv" error={error} />
    </>
  );
}
