import { CircleAlert, CircleCheck } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { BAND_LABEL, bandOf, type Finding, type QualityReport } from "./hub-item";
import { ScoreBadge } from "./score-badge";

function FindingRow({ finding }: { finding: Finding }) {
  const hard = finding.severity === "hard";

  return (
    <li className="flex gap-3 px-4 py-3">
      <CircleAlert aria-hidden className={hard ? "mt-0.5 size-4 shrink-0 text-status-bad" : "mt-0.5 size-4 shrink-0 text-status-warn"} strokeWidth={1.75} />
      <div className="min-w-0 flex-1 text-sm">
        <div className="flex flex-wrap items-center gap-2">
          <span className="font-mono text-[13px] font-medium">{finding.rule}</span>
          <Badge tone={hard ? "danger" : "warning"} className="h-5 px-2">{hard ? "Blocks publishing" : "Advice"}</Badge>
          {finding.weight > 0 && <span className="text-xs text-muted-foreground">−{finding.weight}</span>}
        </div>
        <p className="mt-1 text-secondary">{finding.message}</p>
        {finding.detail && <p className="mt-1 font-mono text-xs text-muted-foreground">{finding.detail}</p>}
        {finding.fix && <p className="mt-1 text-[13px]"><span className="text-muted-foreground">Fix: </span>{finding.fix}</p>}
      </div>
    </li>
  );
}

export function QualityReportPanel({ report, score }: { report: QualityReport | null; score: number | null }) {
  const band = bandOf(report?.score ?? score);
  const findings = report ? [...report.hardFailures, ...report.findings.filter((f) => !report.hardFailures.some((h) => h.rule === f.rule))] : [];

  return (
    <section aria-labelledby="hub-quality" className="overflow-hidden rounded-lg border border-border bg-surface">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-border px-4 py-3">
        <h2 id="hub-quality" className="text-sm font-semibold">Quality report</h2>
        <ScoreBadge score={report?.score ?? score} />
      </div>

      {band === null ? (
        <p className="px-4 py-6 text-sm text-secondary">This version has no quality score.</p>
      ) : (
        <>
          <p className="border-b border-border-subtle px-4 py-3 text-[13px] text-secondary">
            {BAND_LABEL[band]}{report ? `. Minimum to publish is ${report.minimum}.` : "."}
          </p>
          {findings.length === 0 ? (
            <p className="flex items-center gap-2 px-4 py-4 text-sm text-secondary"><CircleCheck aria-hidden className="size-4 text-status-ok" strokeWidth={1.75} />No findings.</p>
          ) : (
            <ul className="divide-y divide-border-subtle">{findings.map((f) => <FindingRow key={f.rule} finding={f} />)}</ul>
          )}
        </>
      )}
    </section>
  );
}
