import type { InputHTMLAttributes, SelectHTMLAttributes } from "react";

export function Input({ label, id, className = "", ...rest }: InputHTMLAttributes<HTMLInputElement> & { label: string; id: string }) {
  return (
    <div className="flex flex-col gap-1">
      <label htmlFor={id} className="text-sm font-medium text-brand-900">
        {label}
      </label>
      <input
        id={id}
        className={`rounded-lg border border-border bg-surface px-3 py-2 text-base text-text ${className}`}
        {...rest}
      />
    </div>
  );
}

export function Select({
  label,
  id,
  options,
  className = "",
  ...rest
}: SelectHTMLAttributes<HTMLSelectElement> & {
  label: string;
  id: string;
  options: { value: string; label: string }[];
}) {
  return (
    <div className="flex flex-col gap-1">
      <label htmlFor={id} className="text-sm font-medium text-brand-900">
        {label}
      </label>
      <select
        id={id}
        className={`rounded-lg border border-border bg-surface px-3 py-2 text-base text-text ${className}`}
        {...rest}
      >
        {options.map((option) => (
          <option key={option.value} value={option.value}>
            {option.label}
          </option>
        ))}
      </select>
    </div>
  );
}
