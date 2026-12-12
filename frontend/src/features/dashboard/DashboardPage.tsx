import { Link, useParams } from "react-router-dom";
import { OccupancyDashboard } from "@/features/dashboard/OccupancyDashboard";

export function DashboardPage() {
  const { id = "" } = useParams();
  return (
    <main className="mx-auto flex max-w-6xl flex-col gap-4 p-4 md:p-8">
      <div className="flex items-center justify-between">
        <h1 className="text-xl font-semibold text-brand-900">Ocupación del vuelo</h1>
        <Link to={`/flights/${id}`} className="text-sm text-brand-600 underline">
          Ver mapa de asientos
        </Link>
      </div>
      <OccupancyDashboard flightId={id} />
    </main>
  );
}
