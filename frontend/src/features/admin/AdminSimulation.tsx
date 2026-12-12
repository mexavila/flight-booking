import { useState } from "react";
import { Button } from "@/components/Button";
import { Card } from "@/components/Card";
import { adminApi } from "@/lib/adminApi";

type Mode = "book" | "lock" | "mixed";

/** Start/stop a demand simulation for this flight (Phase 7). */
export function AdminSimulation({ flightId }: { flightId: string }) {
  const [mode, setMode] = useState<Mode>("mixed");
  const [intervalMs, setIntervalMs] = useState(500);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const toggle = async () => {
    setError(null);
    try {
      const state = await adminApi.simulate(flightId, running ? "stop" : "start", mode, intervalMs);
      setRunning(state.running);
    } catch {
      setError("No se pudo controlar la simulación.");
    }
  };

  return (
    <Card className="flex flex-col gap-3">
      <h2 className="text-base font-semibold text-brand-900">Simulación de demanda</h2>
      <div className="flex flex-wrap items-center gap-2">
        <select
          aria-label="Modo de simulación"
          className="rounded-lg border border-border bg-surface px-2 py-1 text-sm"
          value={mode}
          onChange={(event) => setMode(event.target.value as Mode)}
        >
          <option value="mixed">Mixta</option>
          <option value="book">Reservar</option>
          <option value="lock">Bloquear</option>
        </select>
        <input
          aria-label="Intervalo en milisegundos"
          className="w-24 rounded-lg border border-border bg-surface px-2 py-1 text-sm"
          inputMode="numeric"
          value={intervalMs}
          onChange={(event) => setIntervalMs(Number(event.target.value) || 500)}
        />
        <Button size="sm" onClick={() => void toggle()}>
          {running ? "Detener" : "Iniciar"}
        </Button>
        <span role="status" className="text-sm text-text-muted">
          {running ? "Simulación en curso" : "Detenida"}
        </span>
      </div>
      {error && (
        <p role="alert" className="text-sm text-danger">
          {error}
        </p>
      )}
    </Card>
  );
}
