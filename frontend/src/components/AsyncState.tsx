import { Button } from "@/components/Button";
import { Card } from "@/components/Card";

/**
 * Generic loading / error / empty panel with an accessible retry action, so every
 * async view behaves the same (design-system rule: always show loading/empty/error).
 */
export function AsyncState({
  isLoading,
  isError,
  isEmpty,
  emptyMessage = "No hay resultados.",
  errorMessage = "Ocurrió un error. Intenta de nuevo.",
  onRetry,
}: {
  isLoading: boolean;
  isError: boolean;
  isEmpty?: boolean;
  emptyMessage?: string;
  errorMessage?: string;
  onRetry?: () => void;
}) {
  if (isLoading) {
    return (
      <p aria-busy="true" className="text-text-muted">
        Cargando…
      </p>
    );
  }
  if (isError) {
    return (
      <Card className="flex flex-col items-start gap-2 border-danger">
        <p role="alert" className="text-danger">
          {errorMessage}
        </p>
        {onRetry && (
          <Button variant="secondary" size="sm" onClick={onRetry}>
            Reintentar
          </Button>
        )}
      </Card>
    );
  }
  if (isEmpty) {
    return <p className="text-text-muted">{emptyMessage}</p>;
  }
  return null;
}
