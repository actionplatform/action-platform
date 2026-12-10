import { ArrowRight } from "lucide-react";
import Link from "next/link";
import { Badge } from "@/components/ui/badge";
import type { HubItemRow } from "@/lib/api/hub";
import { actionLabel, KIND_ICON, KIND_LABEL, SCOPE_LABEL, versionLabel } from "./hub-item";
import { ScoreBadge } from "./score-badge";

const SHOWN_TARGETS = 3;

export function HubCard({ item }: { item: HubItemRow }) {
  const Icon = KIND_ICON[item.kind];
  const extra = item.targets.length - SHOWN_TARGETS;

  return (
    <Link
      href={`/hub/${item.id}`}
      aria-label={`${item.name}, ${KIND_LABEL[item.kind]}`}
      className="group flex flex-col rounded-lg border border-border bg-surface p-4 transition-[background-color,border-color,transform] duration-150 ease-out hover:-translate-y-px hover:border-border-hover hover:bg-[#141414] focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-white/[0.18] md:min-h-[196px]"
    >
      <div className="flex items-start gap-3">
        <div className="flex size-11 shrink-0 items-center justify-center rounded-lg border border-[#292929] bg-[#0e0e0e] md:size-[42px]">
          <Icon aria-hidden className="size-[22px] text-secondary" strokeWidth={1.5} />
        </div>
        <div className="min-w-0 flex-1">
          <h3 className="truncate text-base font-semibold leading-6">{item.name}</h3>
          <p className="truncate text-[13px] text-secondary">{KIND_LABEL[item.kind]} · {versionLabel(item.latest)}</p>
        </div>
        <ScoreBadge score={item.quality_score} />
      </div>

      <p className="mt-3 line-clamp-2 text-sm leading-5 text-secondary">{item.description || "No description."}</p>

      <ul aria-label="Scope and targets" className="mt-3 flex flex-wrap gap-1.5">
        <li><Badge className="h-6 px-2">{SCOPE_LABEL[item.scope]}</Badge></li>
        {item.targets.slice(0, SHOWN_TARGETS).map((t) => <li key={t}><Badge className="h-6 px-2 font-mono">{t}</Badge></li>)}
        {extra > 0 && <li><Badge className="h-6 px-2" aria-label={`${extra} more targets`}>+{extra}</Badge></li>}
      </ul>

      <div className="mt-3 flex items-center justify-end border-t border-[#242424] pt-3.5 md:mt-auto">
        <span className="flex min-h-11 items-center gap-1.5 whitespace-nowrap rounded-md bg-primary px-3 text-[13px] font-semibold text-primary-foreground md:h-[34px] md:min-h-0 md:text-xs">
          {actionLabel(item.targets)} <ArrowRight aria-hidden className="size-3.5" strokeWidth={2} />
        </span>
      </div>
    </Link>
  );
}
