import { Badge } from "@/components/ui/badge";
import { cn } from "@/lib/utils";
import { BAND_LABEL, bandOf } from "./hub-item";

const TONE = { excellent: "success", good: "info", low: "warning" } as const;

export function ScoreBadge({ score, className }: { score: number | null | undefined; className?: string }) {
  const band = bandOf(score);

  if (band === null) return <Badge className={cn("shrink-0", className)}>Not scored</Badge>;

  return (
    <Badge tone={TONE[band]} data-band={band} aria-label={`Score ${score}, ${BAND_LABEL[band]}`} className={cn("shrink-0 gap-1 tabular-nums", className)}>
      <span className="font-semibold">{score}</span>
      <span>{BAND_LABEL[band]}</span>
    </Badge>
  );
}
