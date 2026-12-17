import { Check, CircleDashed, Clock, LoaderCircle, X, type LucideIcon } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { cn } from "@/lib/utils";
import { statusLabel, toneOf, type Tone } from "./status";

const ICON: Record<Tone, LucideIcon> = {
  info: LoaderCircle,
  success: Check,
  danger: X,
  warning: Clock,
  neutral: CircleDashed,
};

export function SessionStatusBadge({ status, className }: { status: string; className?: string }) {
  const tone = toneOf(status);
  const Icon = ICON[tone];
  const spinning = tone === "info" && status === "running";

  return (
    <Badge tone={tone} data-status={status} className={cn("h-5 shrink-0 gap-1 whitespace-nowrap px-2 text-[11px] leading-none", className)}>
      <Icon aria-hidden className={cn("size-3", spinning && "motion-safe:animate-spin")} strokeWidth={2} />
      {statusLabel(status)}
    </Badge>
  );
}
