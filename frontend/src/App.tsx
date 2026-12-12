import { Route, Routes } from "react-router-dom";
import { Header } from "@/components/Header";
import { ToastProvider } from "@/components/Toast";
import { SearchPage } from "@/features/flights/SearchPage";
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
        <Route path="/flights/:id" element={<Placeholder title="Mapa de asientos" />} />
        <Route path="/checkout" element={<Placeholder title="Checkout" />} />
        <Route path="/ticket/:code" element={<Placeholder title="Ticket" />} />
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
