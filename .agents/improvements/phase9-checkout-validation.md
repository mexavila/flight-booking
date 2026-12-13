# Improvement 003 — Checkout field validation & input masks (PHASE 9)

> Self-contained spec. The AI must (1) paste the **PHASE 9** block into `GUIA.md` after the last phase (before the final checklist),
> (2) merge **Contract additions** into `.agents/patterns/realtime-events-contract.md` and update the mock-payment row of `GUIA.md §3`
> (CVV is now **3–4 digits**, previously 3), (3) log the change in `GUIA.md §13`, (4) execute P9.0 → P9.5 on branch `feature/checkout-validation`
> following AGENTS.md (analyze-first, tests in `/tests`, run-tests gate, commit per step).
> The checkout already exists: **read the current form first and adapt names/paths; keep its working flows (409/410/402) intact.**
> No new dependencies (no form/validation libraries): pure TypeScript functions + small input components.

## Goal
Checkout fields restrict what can be typed, format themselves, and validate with clear Spanish messages:
passenger name (text only), email (valid), card number (16 digits, `xxxx xxxx xxxx xxxx`), expiry (`MM/YY` auto-format, valid and in the future), CVV (digits, max 4).

## Decisions (do NOT re-decide)
| Field | Typing / formatting | Valid when |
|---|---|---|
| **Passenger name** | Only Unicode letters (`\p{L}`, so accents and ñ work), spaces, apostrophe (`'` `’`) and hyphen. Anything else is stripped as typed and on paste (digits and symbols cannot be entered). Collapse repeated spaces; trim on blur. `autoComplete="name"`. | 2–60 chars and at least 2 letters. |
| **Email** | `trim` + lowercase on blur; `inputMode="email"`, `autoComplete="email"`. | `^[^\s@]+@[^\s@]+\.[^\s@]{2,}$`, no `..`, ≤ 254 chars. Form uses `noValidate` so our messages are shown (not the browser's). |
| **Card number** | State holds **digits only**, max 16 (extra digits ignored, letters/symbols stripped, paste with spaces/dashes accepted). Display grouped `xxxx xxxx xxxx xxxx`. Caret must stay correct when editing in the middle or deleting a space (count digits before the caret). `inputMode="numeric"`, `autoComplete="cc-number"`. | Exactly 16 digits. **No Luhn check** (payment data is fictitious; `4000 0000 0000 0002` must still reach the backend and return `402 PAYMENT_DECLINED`). |
| **Expiry (MM/YY)** | Digits only, max 4, `/` inserted automatically after the month. First digit 2–9 → auto-prefix `0` (`5` → `05/`). Backspace over the `/` removes the previous digit. Paste `MM/YYYY` or `MMYYYY` → converted to `MM/YY`. `autoComplete="cc-exp"`. | Month `01–12`; the card is valid **through the last day of the expiry month** (industry standard, so the current month is still valid), compared with today's date (Bogotá date via the `formatBogota`/time util if it exists *(Phase 8)*, otherwise local date; `now` must be injectable for tests); not more than 20 years ahead. |
| **CVV** | Digits only, max 4, masked (`type="password"` + `inputMode="numeric"`, `autoComplete="cc-csc"`). | 3 or 4 digits. |
| Timing | Sanitize/format on every change. Show a field's error after it is blurred (touched) and for every field on submit. On submit with errors: no request, focus the first invalid field. Submit button is not disabled for being invalid; it is disabled only while submitting. | — |
| Accessibility | Each error under its field: `role="alert"`, input `aria-invalid="true"` and `aria-describedby`. Design tokens only (`--color-danger` for border/text). Mobile numeric keypad via `inputMode`. | — |
| Payload sent | Normalized: name trimmed (single spaces), email lowercase, `card_number` digits only (16), `expiry` `"MM/YY"`, `cvv` digits. Card data is never stored in `localStorage`/`sessionStorage`/URL and never logged. | — |
| Server | Frontend validation is UX, **not security**: the same rules are enforced in the backend (P9.4). | — |

### Messages (Spanish, exact)
| Field | Empty | Invalid |
|---|---|---|
| Nombre | "Ingresa el nombre del pasajero." | "Usa solo letras (mínimo 2)." |
| Correo | "Ingresa tu correo." | "Ingresa un correo válido, por ejemplo nombre@dominio.com." |
| Tarjeta | "Ingresa el número de tarjeta." | "El número debe tener 16 dígitos." |
| Vencimiento | "Ingresa el vencimiento." | incomplete: "Usa el formato MM/YY." · month: "Mes inválido (01–12)." · past: "La tarjeta está vencida." · too far: "Fecha de vencimiento no válida." |
| CVV | "Ingresa el CVV." | "El CVV debe tener 3 o 4 dígitos." |

## Contract additions (merge into the contract doc)
`POST /api/bookings` payment/passenger fields (server-side rules identical to the table above):
`{ passenger:{name, email}, payment:{card_number:"16 digits", expiry:"MM/YY", cvv:"3-4 digits", holder?} }`.
Validation failure → `422` with a stable shape consumed by the form:
`{ "code":"VALIDATION_ERROR", "message":"Revisa los datos del pago.", "fields": { "email":"…", "expiry":"…" } }`
(field keys: `name, email, card_number, expiry, cvv`; messages = the Spanish texts above). Card data must never appear in logs or the database.

---
## PHASE 9 — Checkout validation · branch `feature/checkout-validation`  (paste into GUIA.md)
- [ ] **P9.0 Prepare** — green baseline; read the current `CheckoutForm`, booking DTOs and error handler; paste this phase into GUIA.md, merge contract additions, update §3 CVV rule (3–4), log §13, set pointer, note findings in §14.
- [ ] **P9.1 Pure validators & formatters** — `features/booking/validation.ts` + `format.ts` (no React): `sanitizeName/validateName`, `normalizeEmail/validateEmail`, `formatCardNumber/validateCard`, `formatExpiry(prev, next)/validateExpiry(value, now)`, `sanitizeCvv/validateCvv`. Tests (table-driven, `tests/frontend/features/booking/validation.test.ts`): names (`María José`, `O'Neil`, `Ana-Lucía` ok; `Juan2`, `J@ne`, `A` rejected/stripped); emails (valid, no `@`, no TLD, spaces, `a..b@x.co`); card (letters ignored, 17th digit ignored, paste `4111-1111-1111-1111`, 15 digits invalid); expiry (`5`→`05/`, `1226`→`12/26`, backspace over `/`, paste `12/2030` and `122030`, month `13`/`00` invalid, **with `now` = 2026-12-12: `12/26` valid, `11/26` invalid, `12/47` invalid**); CVV (letters ignored, 5th digit ignored, 2 digits invalid, 3 and 4 valid).
- [ ] **P9.2 Input components** — `NameInput`, `EmailInput`, `CardNumberInput`, `ExpiryInput`, `CvvInput` on the existing `Input` primitive; caret preservation for card/expiry; attributes (`inputMode`, `autoComplete`, `maxLength` where useful, `aria-*`). Tests with `userEvent`: typing `4242abcd424242424242424242` → `4242 4242 4242 4242`; edit in the middle keeps the caret; backspace across a space; expiry flow; CVV masked.
- [ ] **P9.3 Checkout integration** — wire components into `CheckoutForm`: touched/submit validation, error display, focus first invalid, normalized payload, map backend `422.fields` to inputs, keep 410/409/402 flows. Tests: submit with errors → no API call + first invalid focused + messages shown; valid submit → API called with the normalized payload (digits-only card, `MM/YY`, lowercase email); backend 422 fields appear under the right inputs; declined card `4000 0000 0000 0002` still shows the 402 message.
- [ ] **P9.4 Backend mirror validation** — Pydantic validators with the same rules (name regex, email, 16 digits, expiry using the `Clock` port so tests control "now", CVV 3–4), normalization, `422 VALIDATION_ERROR` with `fields`; keep the mock payment decline rule; never log or persist card data. Tests: each rule (valid/invalid), expiry boundary (last day of month valid, next month rolls over), error shape, `caplog` and DB contain no card number/CVV, decline card still `402`.
- [ ] **P9.5 Polish, regression, docs, gate** — a11y pass (labels, `aria-invalid`, tab order, focus), tokens-only styling, full checkout regression (seat → checkout → ticket, plus 410/409/402), README note "Validaciones del pago", ai-log entry. Full gate ALL GREEN → merge.

## Manual test table (for README)
| Field | Type | Expected |
|---|---|---|
| Nombre | `Juan2 Pérez!` | shows `Juan Pérez` (digit and symbol removed) |
| Correo | `juan@correo` → blur | "Ingresa un correo válido, por ejemplo nombre@dominio.com." |
| Tarjeta | `4242424242424242999` | `4242 4242 4242 4242` (extra digits ignored) |
| Tarjeta | `4242 4242` → submit | "El número debe tener 16 dígitos." |
| Vencimiento | `5` → `05/`; `0527` → `05/27` | valid if the month is not past (current month still valid) |
| Vencimiento | `13/30` / `01/20` | "Mes inválido (01–12)." / "La tarjeta está vencida." |
| CVV | `12ab3456` | `1234` (masked) |
| Todo válido | tarjeta `4000 0000 0000 0002` | pago rechazado (402), comportamiento actual intacto |
