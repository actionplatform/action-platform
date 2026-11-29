"use client";

import { Loader2, ShieldCheck, ShieldQuestion } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import { PageHeader } from "@/components/layout/page";
import { buttonVariants } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/empty-state";
import { Panel } from "@/components/ui/panel";
import { relativeTime } from "@/lib/time";
import { ByAppTable } from "./by-app-table";
import { DetailPanel } from "./detail-panel";
import { FindingsTable } from "./findings-table";
import { FixPromptButton } from "./fix-prompt";
import { key, sourcesLabel } from "./format";
import { ScanButton } from "./scan-button";
import { SummaryTiles } from "./summary-tiles";
import { TrendCard } from "./trend-card";
import type { AppSecurity, Filter, Finding, Report, TrendWeek } from "./types";

type Props = {
  projectId: string;
  report: Report;
  apps: AppSecurity[];
  weeks: TrendWeek[];
  accepted: Finding[];
  filter: Filter;
  canScan: boolean;
  canAccept: boolean;
  canOpenPr?: boolean;
  aiFix?: boolean;
  aiFixUnavailable?: string;
};

const DESCRIPTION = "Known vulnerabilities in the dependencies of every app in this project, on main and in what each scope runs.";

export function SecurityView({ projectId, report, apps, weeks, accepted, filter, canScan, canAccept, canOpenPr = false, aiFix = false, aiFixUnavailable }: Props) {
  const [picked, setPicked] = useState<string | null>(null);
  const selected = report.items.find((f) => key(f) === picked) ?? report.items[0] ?? null;
  const never = !report.scanned_at;
  const sources = sourcesLabel([...new Set(apps.flatMap((a) => a.sources))]);

  const status = report.scanning ? (
    <span role="status" className="inline-flex items-center gap-2 text-[13px] text-secondary"><Loader2 className="size-3.5 animate-spin" aria-hidden />Scanning…</span>
  ) : report.scanned_at ? (
    <span suppressHydrationWarning className="text-[13px] text-secondary">Last scan {relativeTime(report.scanned_at)}{sources !== "—" && ` · ${sources}`}</span>
  ) : null;

  const clean = report.summary.total === 0;

  const header = (
    <PageHeader
      title="Security"
      description={DESCRIPTION}
      actions={never ? status : (
        <>
          {status}
          {!clean && <FixPromptButton projectId={projectId} filter={filter === "fixed" ? "all" : filter} />}
          {canScan && <ScanButton projectId={projectId} scanning={report.scanning} />}
        </>
      )}
    />
  );

  if (never) {
    return (
      <>
        {header}
        <Panel>
          {report.scanning ? (
            <EmptyState icon={Loader2} title="Scanning…" text="The first scan is running. The results appear here when it finishes." />
          ) : (
            <EmptyState
              icon={ShieldQuestion}
              title="Not scanned yet"
              text={canScan ? "Scan this project to list known vulnerabilities in the dependencies of its apps." : "No scan has run for this project. A developer can start the first one."}
              action={canScan ? <ScanButton projectId={projectId} scanning={false} variant="default" /> : undefined}
            />
          )}
        </Panel>
      </>
    );
  }

  return (
    <div className="flex flex-col gap-6">
      <div>{header}</div>

      {clean && filter !== "fixed" ? (
        <Panel>
          <EmptyState
            icon={ShieldCheck}
            title="No known vulnerabilities"
            text={`The last scan found nothing in the dependencies of ${apps.length} ${apps.length === 1 ? "app" : "apps"}.`}
            action={report.filters.fixed ? <Link href={`/projects/${projectId}/security?filter=fixed`} className={buttonVariants({ variant: "outline" })}>See {report.filters.fixed} fixed</Link> : undefined}
          />
        </Panel>
      ) : (
        <>
          <SummaryTiles summary={report.summary} />
          <section className="grid grid-cols-1 items-start gap-6 lg:grid-cols-[minmax(0,1fr)_minmax(320px,380px)]">
            <div className="flex min-w-0 flex-col gap-3">
              <FindingsTable
                items={report.items}
                paging={{ total: report.total, page: report.page, per: report.per_page }}
                filter={filter}
                counts={report.filters}
                selected={selected ? key(selected) : null}
                onSelect={(f) => setPicked(key(f))}
              />
              <p className="text-[13px] text-secondary">Ordered by: running in production, then fix available, then severity, then age. One row per vulnerability, however many apps it affects.</p>
            </div>
            {selected && <DetailPanel key={key(selected)} projectId={projectId} finding={selected} canAccept={canAccept} canOpenPr={canOpenPr} aiFix={aiFix} aiFixUnavailable={aiFixUnavailable} />}
          </section>
        </>
      )}

      <section className="grid grid-cols-1 items-start gap-6 lg:grid-cols-[minmax(0,1fr)_minmax(320px,380px)]">
        <div className="min-w-0"><ByAppTable apps={apps} /></div>
        <TrendCard weeks={weeks} accepted={accepted} />
      </section>
    </div>
  );
}
