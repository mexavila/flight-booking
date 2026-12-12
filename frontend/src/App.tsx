import { Route, Routes } from "react-router-dom";
import { Header } from "@/components/Header";
import { ToastProvider } from "@/components/Toast";
import { SearchPage } from "@/features/flights/SearchPage";
import { AdminFlightPage } from "@/features/admin/AdminFlightPage";
import { AdminPage } from "@/features/admin/AdminPage";
import { CheckoutPage } from "@/features/booking/CheckoutPage";
import { DashboardPage } from "@/features/dashboard/DashboardPage";
import { TicketPage } from "@/features/booking/TicketPage";
import { SeatMapPage } from "@/features/seats/SeatMapPage";
import { ConnectionProvider, useConnection } from "@/lib/connection";

function Shell() {
  const { status } = useConnection();
  return (
    <>
      <Header status={status} />
      <Routes>
        <Route path="/" element={<SearchPage />} />
        <Route path="/flights/:id" element={<SeatMapPage />} />
        <Route path="/checkout" element={<CheckoutPage />} />
        <Route path="/ticket/:code" element={<TicketPage />} />
        <Route path="/dashboard/:id" element={<DashboardPage />} />
        {/* Phase 7 test tool: intentionally NOT linked from the public navigation. */}
        <Route path="/admin" element={<AdminPage />} />
        <Route path="/admin/flights/:id" element={<AdminFlightPage />} />
      </Routes>
    </>
  );
}

export function App() {
  return (
    <ConnectionProvider>
      <ToastProvider>
        <Shell />
      </ToastProvider>
    </ConnectionProvider>
  );
}
