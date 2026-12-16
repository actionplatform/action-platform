import { Badge } from "@/components/ui/badge";

const STATES: Record<string, { label: string; tone: "success" | "warning" | "danger" | "neutral" }> = {
  healthy: { label: "Healthy", tone: "success" },
  degraded: { label: "Degraded", tone: "warning" },
  down: { label: "Down", tone: "danger" },
  unknown: { label: "Unknown", tone: "neutral" },
};

export function HealthBadge({ state, className }: { state: string; className?: string }) {
  const meta = STATES[state] ?? STATES.unknown;

  return <Badge tone={meta.tone} className={className}>{meta.label}</Badge>;
}
