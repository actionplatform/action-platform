import { Badge } from "@/components/ui/badge";

const LABELS = { enabled: "Enabled", disabled: "Disabled", "coming-soon": "Coming soon" } as const;
const TONES = { enabled: "success", disabled: "neutral", "coming-soon": "neutral" } as const;

export type ServiceStatus = keyof typeof LABELS;

export function ServiceStatusBadge({ status, className }: { status: ServiceStatus; className?: string }) {
  return <Badge tone={TONES[status]} className={className}>{LABELS[status]}</Badge>;
}
