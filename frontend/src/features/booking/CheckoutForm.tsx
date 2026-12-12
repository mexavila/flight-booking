import { useState } from "react";
import { Button } from "@/components/Button";
import { Card } from "@/components/Card";
import {
  CardNumberInput,
  CvvInput,
  EmailInput,
  ExpiryInput,
  NameInput,
} from "@/features/booking/CheckoutInputs";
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

export interface CheckoutValues {
  name: string;
  email: string;
  number: string;
  expiry: string;
  cvv: string;
}

export type FieldErrors = Partial<Record<keyof CheckoutValues, string>>;

const FIELD_ORDER: (keyof CheckoutValues)[] = [
  "name",
  "email",
  "number",
  "expiry",
  "cvv",
];

export function validate(values: CheckoutValues): FieldErrors {
  const errors: FieldErrors = {};
  const nameError = validateName(values.name);
  const emailError = validateEmail(values.email);
  const cardError = validateCard(values.number);
  const expiryError = validateExpiry(values.expiry);
  const cvvError = validateCvv(values.cvv);
  if (nameError) errors.name = nameError;
  if (emailError) errors.email = emailError;
  if (cardError) errors.number = cardError;
  if (expiryError) errors.expiry = expiryError;
  if (cvvError) errors.cvv = cvvError;
  return errors;
}

export function CheckoutForm({
  onSubmit,
  pending,
  serverErrors = {},
}: {
  onSubmit: (values: CheckoutValues) => void;
  pending: boolean;
  serverErrors?: FieldErrors;
}) {
  const [values, setValues] = useState<CheckoutValues>({
    name: "",
    email: "",
    number: "",
    expiry: "",
    cvv: "",
  });
  const [touched, setTouched] = useState<Partial<Record<keyof CheckoutValues, boolean>>>({});
  const [submitted, setSubmitted] = useState(false);
  const [dismissedServerErrors, setDismissedServerErrors] = useState<
    Partial<Record<keyof CheckoutValues, boolean>>
  >({});

  const update = (field: keyof CheckoutValues, value: string) => {
    if (values[field] !== value) {
      setDismissedServerErrors((prev) => ({ ...prev, [field]: true }));
    }
    setValues((prev) => ({ ...prev, [field]: value }));
  };
  const markTouched = (field: keyof CheckoutValues) =>
    setTouched((prev) => ({ ...prev, [field]: true }));
  const validationErrors = validate(values);
  const errorFor = (field: keyof CheckoutValues) => {
    if (serverErrors[field] && !dismissedServerErrors[field]) {
      return serverErrors[field];
    }
    return submitted || touched[field] ? validationErrors[field] : undefined;
  };

  return (
    <Card>
      <form
        className="grid grid-cols-1 gap-3 sm:grid-cols-2"
        noValidate
        onSubmit={(event) => {
          event.preventDefault();
          const found = validate(values);
          setSubmitted(true);
          setDismissedServerErrors({});
          const firstInvalid = FIELD_ORDER.find((field) => found[field]);
          if (firstInvalid) {
            document.getElementById(firstInvalid)?.focus();
            return;
          }
          onSubmit({
            name: sanitizeName(values.name).trim(),
            email: normalizeEmail(values.email),
            number: values.number.replace(/\D/g, "").slice(0, 16),
            expiry: values.expiry,
            cvv: sanitizeCvv(values.cvv),
          });
        }}
      >
        <NameInput
          value={values.name}
          onChange={(value) => update("name", value)}
          onBlur={() => markTouched("name")}
          error={errorFor("name")}
        />
        <EmailInput
          value={values.email}
          onChange={(value) => update("email", value)}
          onBlur={() => markTouched("email")}
          error={errorFor("email")}
        />
        <CardNumberInput
          value={values.number}
          onChange={(value) => update("number", value)}
          onBlur={() => markTouched("number")}
          error={errorFor("number")}
        />
        <ExpiryInput
          value={values.expiry}
          onChange={(value) => update("expiry", value)}
          onBlur={() => markTouched("expiry")}
          error={errorFor("expiry")}
        />
        <CvvInput
          value={values.cvv}
          onChange={(value) => update("cvv", value)}
          onBlur={() => markTouched("cvv")}
          error={errorFor("cvv")}
        />
        <div className="sm:col-span-2">
          <Button type="submit" disabled={pending}>
            {pending ? "Procesando…" : "Confirmar y pagar"}
          </Button>
        </div>
      </form>
    </Card>
  );
}
