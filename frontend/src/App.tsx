import { Route, Routes } from "react-router-dom";

function Placeholder({ title }: { title: string }) {
  return (
    <main className="mx-auto max-w-6xl p-4 md:p-8">
      <h1 className="text-xl font-semibold text-brand-900">{title}</h1>
    </main>
  );
}

export function App() {
  return (
    <Routes>
      <Route path="/" element={<Placeholder title="Buscar vuelos" />} />
      <Route path="/flights/:id" element={<Placeholder title="Mapa de asientos" />} />
      <Route path="/checkout" element={<Placeholder title="Checkout" />} />
      <Route path="/ticket/:code" element={<Placeholder title="Ticket" />} />
      <Route path="/dashboard/:id" element={<Placeholder title="Ocupación" />} />
    </Routes>
  );
}
