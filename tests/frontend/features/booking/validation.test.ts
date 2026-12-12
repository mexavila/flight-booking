import {
  normalizeEmail,
  sanitizeCvv,
  sanitizeName,
  validateCard,
  validateCvv,
  validateEmail,
  validateExpiry,
  validateName,
} from "@/features/booking/validation";
import { formatCardNumber, formatExpiry } from "@/features/booking/format";

describe("checkout validation and formatting", () => {
  it.each([
    ["María José", "María José"],
    ["O'Neil", "O'Neil"],
    ["Ana-Lucía", "Ana-Lucía"],
    ["Juan2 Pérez!", "Juan Pérez"],
  ])("sanitizes passenger name %s to %s", (input, expected) => {
    expect(sanitizeName(input)).toBe(expected);
  });

  it.each(["María José", "O'Neil", "Ana-Lucía"])(
    "accepts a passenger name with Unicode letters and allowed punctuation: %s",
    (name) => {
      expect(validateName(name)).toBeUndefined();
    },
  );

  it.each([
    ["", "Ingresa el nombre del pasajero."],
    ["A", "Usa solo letras (mínimo 2)."],
    ["Juan2", "Usa solo letras (mínimo 2)."],
    ["J@ne", "Usa solo letras (mínimo 2)."],
    ["A".repeat(61), "Usa solo letras (mínimo 2)."],
  ])("rejects passenger name %j with the appropriate message", (name, message) => {
    expect(validateName(name)).toBe(message);
  });

  it("normalizes email by trimming and lowercasing", () => {
    expect(normalizeEmail(" Ana@EXAMPLE.COM ")).toBe("ana@example.com");
  });

  it.each([
    ["ana@example.com", undefined],
    ["", "Ingresa tu correo."],
    ["bad", "Ingresa un correo válido, por ejemplo nombre@dominio.com."],
    ["ana@correo", "Ingresa un correo válido, por ejemplo nombre@dominio.com."],
    ["a..b@x.co", "Ingresa un correo válido, por ejemplo nombre@dominio.com."],
    ["ana @example.com", "Ingresa un correo válido, por ejemplo nombre@dominio.com."],
  ])("validates email %j", (email, message) => {
    expect(validateEmail(email)).toBe(message);
  });

  it("formats only the first 16 card digits into groups", () => {
    expect(formatCardNumber("4242abcd424242424242424242")).toBe("4242 4242 4242 4242");
    expect(formatCardNumber("4111-1111-1111-1111")).toBe("4111 1111 1111 1111");
  });

  it.each([
    ["", "Ingresa el número de tarjeta."],
    ["4111 1111 1111 111", "El número debe tener 16 dígitos."],
    ["4111 1111 1111 1111", undefined],
  ])("validates card number %j", (number, message) => {
    expect(validateCard(number)).toBe(message);
  });

  it.each([
    ["", "Ingresa el vencimiento."],
    ["5", "Usa el formato MM/YY."],
    ["00/26", "Mes inválido (01–12)."],
    ["13/26", "Mes inválido (01–12)."],
    ["11/26", "La tarjeta está vencida."],
    ["12/47", "Fecha de vencimiento no válida."],
    ["12/26", undefined],
  ])("validates expiry %j using the injected date", (expiry, message) => {
    expect(validateExpiry(expiry, new Date("2026-12-12T12:00:00Z"))).toBe(message);
  });

  it("formats expiry keystrokes, backspace over slash, and year pastes", () => {
    expect(formatExpiry("", "5")).toBe("05/");
    expect(formatExpiry("", "1226")).toBe("12/26");
    expect(formatExpiry("12/", "12")).toBe("1");
    expect(formatExpiry("", "12/2030")).toBe("12/30");
    expect(formatExpiry("", "122030")).toBe("12/30");
  });

  it("sanitizes CVV to at most four digits", () => {
    expect(sanitizeCvv("12ab3456")).toBe("1234");
  });

  it.each([
    ["", "Ingresa el CVV."],
    ["12", "El CVV debe tener 3 o 4 dígitos."],
    ["123", undefined],
    ["1234", undefined],
  ])("validates CVV %j", (cvv, message) => {
    expect(validateCvv(cvv)).toBe(message);
  });
});
