import { AdminGate } from "@/features/admin/AdminGate";
import { AdminFlightsPanel } from "@/features/admin/AdminFlightsPanel";

export function AdminPage() {
  return (
    <main className="mx-auto max-w-6xl p-4 md:p-8">
      <AdminGate>
        <AdminFlightsPanel />
      </AdminGate>
    </main>
  );
}
