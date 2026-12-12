import { Route, Routes } from "react-router-dom";
import { Header } from "@/components/Header";
import { ToastProvider } from "@/components/Toast";
import { SearchPage } from "@/features/flights/SearchPage";
import { CheckoutPage } from "@/features/booking/CheckoutPage";
import { TicketPage } from "@/features/booking/TicketPage";
import { SeatMapPage } from "@/features/seats/SeatMapPage";
import { ConnectionProvider, useConnection } from "@/lib/connection";

function Placeholder({ title }: { title: string }) {
  return (
    <main className="mx-auto max-w-6xl p-4 md:p-8">
      <h1 className="text-xl font-semibold text-brand-900">{title}</h1>
    </main>
  );
}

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
        <Route path="/dashboard/:id" element={<Placeholder title="Ocupación" />} />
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
