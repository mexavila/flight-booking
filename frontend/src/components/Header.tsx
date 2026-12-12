import { Link } from "react-router-dom";
import { ConnectionIndicator } from "@/components/ConnectionIndicator";
import type { ConnectionStatus } from "@/lib/ws";

export function Header({ status }: { status: ConnectionStatus }) {
  return (
    <header className="bg-brand-900 px-4 py-3 text-white">
      <div className="mx-auto flex max-w-6xl items-center justify-between">
        <Link to="/" className="text-lg font-semibold">
          Vuelos en vivo
        </Link>
        <ConnectionIndicator status={status} />
      </div>
    </header>
  );
}
