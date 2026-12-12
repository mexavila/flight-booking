import type { SeatVisual } from "@/features/seats/Seat";

const ITEMS: { state: SeatVisual; label: string; dot: string; icon: string }[] = [
  { state: "AVAILABLE", label: "Disponible", dot: "bg-seat-available border-success", icon: "○" },
  { state: "LOCKED", label: "Bloqueado", dot: "bg-seat-locked border-warning", icon: "◷" },
  { state: "MINE", label: "Tu selección", dot: "bg-seat-mine border-brand-600", icon: "✓" },
  { state: "BOOKED", label: "Ocupado", dot: "bg-seat-booked border-border", icon: "✕" },
];

export function Legend() {
  return (
    <ul className="flex flex-wrap gap-4 text-sm text-text-muted" aria-label="Leyenda de asientos">
      {ITEMS.map((item) => (
        <li key={item.state} className="flex items-center gap-2">
          <span className={`flex h-5 w-5 items-center justify-center rounded-md border text-xs ${item.dot}`} aria-hidden="true">
            {item.icon}
          </span>
          {item.label}
        </li>
      ))}
    </ul>
  );
}
