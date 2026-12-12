export function formatCardNumber(value: string): string {
  const digits = value.replace(/\D/g, "").slice(0, 16);
  return digits.match(/.{1,4}/g)?.join(" ") ?? "";
}

export function formatExpiry(previousValue: string, nextValue: string): string {
  const nextDigits = nextValue.replace(/\D/g, "");

  if (
    previousValue.endsWith("/") &&
    nextValue === previousValue.slice(0, -1)
  ) {
    return nextDigits.slice(0, -1);
  }

  const pastedWithYear = nextValue.match(/^\s*(\d{2})\s*\/\s*(\d{4})\s*$/);
  if (pastedWithYear) return `${pastedWithYear[1]}/${pastedWithYear[2].slice(-2)}`;
  if (/^\d{6}$/.test(nextDigits)) {
    return `${nextDigits.slice(0, 2)}/${nextDigits.slice(-2)}`;
  }

  const digits = nextDigits.slice(0, 4);
  if (digits.length === 0) return "";
  if (digits.length === 1) {
    return Number(digits) > 1 ? `0${digits}/` : digits;
  }
  if (digits.length === 2) return `${digits}/`;

  return `${digits.slice(0, 2)}/${digits.slice(2)}`;
}
