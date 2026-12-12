import type { ConnectionStatus } from "@/lib/ws";

const LABEL: Record<ConnectionStatus, string> = {
  connecting: "Conectando…",
  connected: "En vivo",
  reconnecting: "Reconectando…",
};

const DOT: Record<ConnectionStatus, string> = {
  connecting: "bg-warning",
  connected: "bg-success",
  reconnecting: "bg-warning",
};

export function ConnectionIndicator({ status }: { status: ConnectionStatus }) {
  return (
    <span className="inline-flex items-center gap-2 text-sm text-white" aria-live="polite">
      <span className={`h-2 w-2 rounded-full ${DOT[status]}`} aria-hidden="true" />
      {LABEL[status]}
    </span>
  );
}
