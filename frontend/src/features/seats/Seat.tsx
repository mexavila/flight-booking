import type { SeatState } from "@/lib/api";

export type SeatVisual = SeatState | "MINE" | "DISABLED";

const STYLES: Record<SeatVisual, string> = {
  AVAILABLE: "bg-seat-available border-success text-text",
  LOCKED: "bg-seat-locked border-warning text-text",
  MINE: "bg-seat-mine border-brand-600 text-white",
  BOOKED: "bg-seat-booked border-border text-text-muted",
  DISABLED: "bg-seat-booked border-border text-text-muted",
};

const ICON: Record<SeatVisual, string> = {
  AVAILABLE: "○",
  LOCKED: "◷",
  MINE: "✓",
  BOOKED: "✕",
  DISABLED: "✕",
};

const LABEL: Record<SeatVisual, string> = {
  AVAILABLE: "disponible",
  LOCKED: "bloqueado",
  MINE: "seleccionado por ti",
  BOOKED: "ocupado",
  DISABLED: "no disponible",
};

export interface SeatProps {
  seat: string;
  state: SeatVisual;
  onClick?: (seat: string) => void;
  countdown?: string;
  flash?: boolean;
}

export function Seat({ seat, state, onClick, countdown, flash }: SeatProps) {
  const interactive = state === "AVAILABLE" || state === "MINE";
  const disabled = !interactive;
  const flashClass = flash ? "ring-2 ring-brand-600" : "";
  return (
    <button
      type="button"
      disabled={disabled}
      onClick={() => onClick?.(seat)}
      aria-label={`Asiento ${seat}, ${LABEL[state]}`}
      aria-pressed={state === "MINE"}
      title={countdown ? `${countdown}` : undefined}
      className={`flex h-10 w-10 items-center justify-center rounded-md border text-xs font-medium transition-colors duration-150 disabled:cursor-not-allowed sm:h-8 sm:w-8 ${STYLES[state]} ${flashClass}`}
    >
      {ICON[state]}
    </button>
  );
}
