import type { ReactNode } from "react";

type Tone = "success" | "warning" | "danger" | "neutral";

const TONES: Record<Tone, string> = {
  success: "bg-success",
  warning: "bg-warning",
  danger: "bg-danger",
  neutral: "bg-brand-100 text-brand-900",
};

export function Badge({ tone, children }: { tone: Tone; children: ReactNode }) {
  const isNeutral = tone === "neutral";
  const color = isNeutral ? "" : "text-white";
  return (
    <span
      className={`inline-flex items-center rounded-full px-3 py-1 text-xs font-medium ${color} ${TONES[tone]}`}
    >
      {children}
    </span>
  );
}
