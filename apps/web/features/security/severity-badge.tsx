import { Badge } from "@/components/ui/badge";
import { cn } from "@/lib/utils";
import { SEVERITY_LABEL } from "./format";
import type { Severity } from "./types";

const TONE: Record<Severity, string> = {
  critical: "border-foreground bg-foreground font-semibold text-primary-foreground",
  high: "border-foreground font-semibold text-foreground",
  medium: "border-border-hover text-foreground/80",
  low: "border-border text-secondary",
  unknown: "border-dashed border-border text-muted-foreground",
};

export const DOT: Record<Severity, string> = {
  critical: "bg-foreground",
  high: "bg-foreground/70",
  medium: "bg-foreground/45",
  low: "bg-foreground/25",
  unknown: "bg-foreground/10",
};

export function SeverityBadge({ severity, className }: { severity: Severity; className?: string }) {
  return <Badge className={cn(TONE[severity], className)}>{SEVERITY_LABEL[severity]}</Badge>;
}
