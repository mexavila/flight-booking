import { useState } from "react";
import { Button } from "@/components/Button";
import { Input, Select } from "@/components/Input";
import type { SearchParams } from "@/lib/api";
import { defaultSearchParams } from "@/features/flights/searchDefaults";

const AIRPORTS = [
  { value: "", label: "Cualquiera" },
  { value: "BOG", label: "BOG — Bogotá" },
  { value: "MDE", label: "MDE — Medellín" },
  { value: "CLO", label: "CLO — Cali" },
  { value: "CTG", label: "CTG — Cartagena" },
  { value: "MIA", label: "MIA — Miami" },
];

export function SearchForm({ onSearch }: { onSearch: (params: SearchParams) => void }) {
  const defaults = defaultSearchParams();
  const [origin, setOrigin] = useState(defaults.origin ?? "");
  const [destination, setDestination] = useState("");
  const [date, setDate] = useState(defaults.date ?? "");

  return (
    <form
      className="grid grid-cols-1 gap-3 md:grid-cols-4 md:items-end"
      onSubmit={(e) => {
        e.preventDefault();
        onSearch({ origin: origin || undefined, destination: destination || undefined, date: date || undefined });
      }}
    >
      <Select
        id="origin"
        label="Origen"
        value={origin}
        onChange={(e) => setOrigin(e.target.value)}
        options={AIRPORTS}
      />
      <Select
        id="destination"
        label="Destino"
        value={destination}
        onChange={(e) => setDestination(e.target.value)}
        options={AIRPORTS}
      />
      <Input id="date" label="Fecha" type="date" value={date} onChange={(e) => setDate(e.target.value)} />
      <Button type="submit">Buscar vuelos</Button>
    </form>
  );
}
