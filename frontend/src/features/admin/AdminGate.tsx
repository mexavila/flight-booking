import { useState, type FormEvent, type ReactNode } from "react";
import { Button } from "@/components/Button";
import { Card } from "@/components/Card";
import { Input } from "@/components/Input";
import { adminApi, adminErrorMessage, clearAdminToken, getAdminToken, setAdminToken } from "@/lib/adminApi";

/**
 * Token gate for the admin area. Verifies the token against the API before storing it in
 * `sessionStorage`; exposes a "Salir" action that clears it.
 */
export function AdminGate({ children }: { children: ReactNode }) {
  const [token, setToken] = useState<string | null>(getAdminToken());
  const [error, setError] = useState<string | null>(null);
  const [checking, setChecking] = useState(false);

  const submit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const candidate = String(form.get("token") ?? "").trim();
    if (!candidate) {
      setError("Escribe el token de administración.");
      return;
    }
    setChecking(true);
    setError(null);
    setAdminToken(candidate);
    try {
      await adminApi.listSimulations();
      setToken(candidate);
    } catch (err) {
      clearAdminToken();
      const status = (err as { status?: number }).status ?? 0;
      const code = (err as { code?: string }).code ?? "UNKNOWN";
      setError(adminErrorMessage(code, status));
    } finally {
      setChecking(false);
    }
  };

  if (token) {
    return (
      <div className="flex flex-col gap-4">
        <div className="flex items-center justify-between">
          <p className="text-sm text-text-muted">Sesión de administración activa</p>
          <Button
            variant="ghost"
            size="sm"
            onClick={() => {
              clearAdminToken();
              setToken(null);
            }}
          >
            Salir
          </Button>
        </div>
        {children}
      </div>
    );
  }

  return (
    <Card className="max-w-md">
      <form className="flex flex-col gap-3" onSubmit={submit}>
        <h1 className="text-lg font-semibold text-brand-900">Panel de administración</h1>
        <p className="text-sm text-text-muted">
          Herramienta de pruebas en tiempo real. Introduce el token del servidor.
        </p>
        <Input id="admin-token" label="Token" name="token" type="password" autoComplete="off" />
        {error && (
          <p role="alert" className="text-sm text-danger">
            {error}
          </p>
        )}
        <Button type="submit" disabled={checking}>
          {checking ? "Verificando…" : "Entrar"}
        </Button>
      </form>
    </Card>
  );
}
