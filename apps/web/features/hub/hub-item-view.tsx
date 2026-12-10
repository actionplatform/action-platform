import { PageHeader } from "@/components/layout/page";
import { Badge } from "@/components/ui/badge";
import type { HubItemDetail } from "@/lib/api/hub";
import { InstallPanel } from "./install-panel";
import { KIND_ICON, KIND_LABEL, parseReport, SCOPE_LABEL, versionLabel } from "./hub-item";
import { QualityReportPanel } from "./quality-report";
import { ScoreBadge } from "./score-badge";
import { VersionsList } from "./versions-list";

export function HubItemView({ item, canYank, actions }: { item: HubItemDetail; canYank: boolean; actions?: React.ReactNode }) {
  const Icon = KIND_ICON[item.kind];
  const latest = item.versions.find((v) => v.version === item.latest) ?? null;

  return (
    <>
      <PageHeader
        title={item.name}
        badge={<ScoreBadge score={item.quality_score} />}
        description={item.description || undefined}
        actions={actions}
      />

      <div className="mb-6 flex flex-wrap items-center gap-2 text-[13px] text-secondary">
        <Icon aria-hidden className="size-4" strokeWidth={1.5} />
        <span>{KIND_LABEL[item.kind]} · {versionLabel(item.latest)}</span>
        <Badge className="h-6 px-2">{SCOPE_LABEL[item.scope]}</Badge>
        {item.tags.map((t) => <Badge key={t} className="h-6 px-2">{t}</Badge>)}
      </div>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        <div className="space-y-4 lg:col-span-2">
          <QualityReportPanel report={parseReport(latest?.quality_report)} score={latest?.quality_score ?? item.quality_score ?? null} />
          <VersionsList itemId={item.id} versions={item.versions} canYank={canYank} />
        </div>

        <div className="space-y-4">
          <InstallPanel key={item.latest ?? "none"} itemId={item.id} version={item.latest ?? null} targets={item.targets} />
          <section aria-labelledby="hub-targets" className="rounded-lg border border-border bg-surface p-4">
            <h2 id="hub-targets" className="text-sm font-semibold">Targets</h2>
            {item.targets.length === 0 ? (
              <p className="mt-2 text-sm text-secondary">The package does not restrict its targets.</p>
            ) : (
              <ul className="mt-3 flex flex-wrap gap-1.5">{item.targets.map((t) => <li key={t}><Badge className="h-6 px-2 font-mono">{t}</Badge></li>)}</ul>
            )}
          </section>
        </div>
      </div>
    </>
  );
}
