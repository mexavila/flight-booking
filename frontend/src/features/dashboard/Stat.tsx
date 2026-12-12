import { Card } from "@/components/Card";

export function Stat({ label, value, testId }: { label: string; value: number; testId?: string }) {
  return (
    <Card className="flex flex-col gap-1">
      <span className="text-sm text-text-muted">{label}</span>
      <span className="text-2xl font-semibold tabular-nums text-brand-900" data-testid={testId}>
        {value}
      </span>
    </Card>
  );
}
