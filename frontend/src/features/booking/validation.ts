import { bogotaToday } from "@/lib/format";

const EMPTY_NAME = "Ingresa el nombre del pasajero.";
const INVALID_NAME = "Usa solo letras (mínimo 2).";
const EMPTY_EMAIL = "Ingresa tu correo.";
const INVALID_EMAIL =
  "Ingresa un correo válido, por ejemplo nombre@dominio.com.";
const EMPTY_CARD = "Ingresa el número de tarjeta.";
const INVALID_CARD = "El número debe tener 16 dígitos.";
const EMPTY_EXPIRY = "Ingresa el vencimiento.";
const INVALID_EXPIRY_FORMAT = "Usa el formato MM/YY.";
const INVALID_EXPIRY_MONTH = "Mes inválido (01–12).";
const EXPIRED_CARD = "La tarjeta está vencida.";
const INVALID_EXPIRY_DATE = "Fecha de vencimiento no válida.";
const EMPTY_CVV = "Ingresa el CVV.";
const INVALID_CVV = "El CVV debe tener 3 o 4 dígitos.";

export function sanitizeName(value: string): string {
  return value
    .replace(/[^\p{L}\s'’-]/gu, "")
    .replace(/\s+/g, " ");
}

export function validateName(value: string): string | undefined {
  const name = value.trim();
  if (!name) return EMPTY_NAME;
  const letterCount = name.match(/\p{L}/gu)?.length ?? 0;
  if (
    name.length < 2 ||
    name.length > 60 ||
    letterCount < 2 ||
    /[^\p{L}\s'’-]/u.test(name)
  ) {
    return INVALID_NAME;
  }
  return undefined;
}

export function normalizeEmail(value: string): string {
  return value.trim().toLowerCase();
}

export function validateEmail(value: string): string | undefined {
  const email = normalizeEmail(value);
  if (!email) return EMPTY_EMAIL;
  if (
    email.length > 254 ||
    email.includes("..") ||
    !/^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(email)
  ) {
    return INVALID_EMAIL;
  }
  return undefined;
}

export function validateCard(value: string): string | undefined {
  const digits = value.replace(/\D/g, "");
  if (!digits) return EMPTY_CARD;
  if (digits.length !== 16) return INVALID_CARD;
  return undefined;
}

export function validateExpiry(
  value: string,
  now: Date = new Date(),
): string | undefined {
  if (!value.trim()) return EMPTY_EXPIRY;
  if (!/^\d{2}\/\d{2}$/.test(value)) return INVALID_EXPIRY_FORMAT;

  const month = Number(value.slice(0, 2));
  if (month < 1 || month > 12) return INVALID_EXPIRY_MONTH;

  const [currentYear, currentMonth] = bogotaToday(now)
    .split("-")
    .map(Number);
  const expiryYear = 2000 + Number(value.slice(3, 5));
  const currentMonthIndex = currentYear * 12 + currentMonth;
  const expiryMonthIndex = expiryYear * 12 + month;

  if (expiryMonthIndex < currentMonthIndex) return EXPIRED_CARD;
  if (expiryMonthIndex > currentMonthIndex + 20 * 12) {
    return INVALID_EXPIRY_DATE;
  }
  return undefined;
}

export function sanitizeCvv(value: string): string {
  return value.replace(/\D/g, "").slice(0, 4);
}

export function validateCvv(value: string): string | undefined {
  if (!value) return EMPTY_CVV;
  if (!/^\d{3,4}$/.test(value)) return INVALID_CVV;
  return undefined;
}
