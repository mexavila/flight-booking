import { useParams } from "react-router-dom";
import { AdminGate } from "@/features/admin/AdminGate";
import { AdminSeatManager } from "@/features/admin/AdminSeatManager";

export function AdminFlightPage() {
  const { id = "" } = useParams();
  return (
    <main className="mx-auto max-w-6xl p-4 md:p-8">
      <AdminGate>
        <AdminSeatManager flightId={id} />
      </AdminGate>
    </main>
  );
}
