import { useState } from "react";
import { Button } from "@/components/Button";
import { Card } from "@/components/Card";
import { Input } from "@/components/Input";
import {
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
}: {
  onSubmit: (values: CheckoutValues) => void;
  pending: boolean;
}) {
  const [values, setValues] = useState<CheckoutValues>({
    name: "",
    email: "",
    number: "",
    expiry: "",
    cvv: "",
  });
  const [errors, setErrors] = useState<FieldErrors>({});

  const update = (field: keyof CheckoutValues, value: string) =>
    setValues((prev) => ({ ...prev, [field]: value }));

  return (
    <Card>
      <form
        className="grid grid-cols-1 gap-3 sm:grid-cols-2"
        onSubmit={(event) => {
          event.preventDefault();
          const found = validate(values);
          setErrors(found);
          if (Object.keys(found).length === 0) onSubmit(values);
        }}
      >
        <Input id="name" label="Nombre del pasajero" value={values.name} onChange={(e) => update("name", e.target.value)} aria-invalid={Boolean(errors.name)} />
        {errors.name && <p role="alert" className="text-sm text-danger">{errors.name}</p>}
        <Input id="email" label="Correo" type="email" value={values.email} onChange={(e) => update("email", e.target.value)} aria-invalid={Boolean(errors.email)} />
        {errors.email && <p role="alert" className="text-sm text-danger">{errors.email}</p>}
        <Input id="number" label="Número de tarjeta" inputMode="numeric" value={values.number} onChange={(e) => update("number", e.target.value)} aria-invalid={Boolean(errors.number)} />
        {errors.number && <p role="alert" className="text-sm text-danger">{errors.number}</p>}
        <Input id="expiry" label="Vencimiento (MM/YY)" value={values.expiry} onChange={(e) => update("expiry", e.target.value)} aria-invalid={Boolean(errors.expiry)} />
        {errors.expiry && <p role="alert" className="text-sm text-danger">{errors.expiry}</p>}
        <Input id="cvv" label="CVV" inputMode="numeric" value={values.cvv} onChange={(e) => update("cvv", e.target.value)} aria-invalid={Boolean(errors.cvv)} />
        {errors.cvv && <p role="alert" className="text-sm text-danger">{errors.cvv}</p>}
        <div className="sm:col-span-2">
          <Button type="submit" disabled={pending}>
            {pending ? "Procesando…" : "Confirmar y pagar"}
          </Button>
        </div>
      </form>
    </Card>
  );
}
