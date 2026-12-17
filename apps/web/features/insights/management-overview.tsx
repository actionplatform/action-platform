import Link from "next/link";
import { EmptyState } from "@/components/ui/empty-state";
import { Table, TBody, Td, Th, Tr } from "@/components/ui/table";
import type { Insights, InsightsOverview } from "@/lib/insights";
import { Boxes } from "lucide-react";
import { formatDuration } from "@/lib/time";
import { count, HEALTH_LABELS, percent, signed, toneOf } from "./management-format";
import { collectingText, Kpi, Pager, Pill, Section } from "./management-parts";
import type { Period } from "./management-url";

const HEALTH_TONE = { at_risk: "bad", attention: "warn", healthy: "ok" } as const;

function isoWeek(iso: string): number {
  const d = new Date(`${iso}T00:00:00Z`);
  const day = (d.getUTCDay() + 6) % 7;
  d.setUTCDate(d.getUTCDate() - day + 3);
  const firstThursday = new Date(Date.UTC(d.getUTCFullYear(), 0, 4));
  return 1 + Math.round(((d.getTime() - firstThursday.getTime()) / 86400000 - 3 + ((firstThursday.getUTCDay() + 6) % 7)) / 7);
}

function Kpis({ data, overview }: { data: Insights; overview: InsightsOverview }) {
  const k = overview.kpis;
  const waiting = data.collecting.includes("lead_time") ? collectingText(data.collecting_since) : null;
  return (
    <section aria-label="Key figures" className="grid grid-cols-2 gap-3 md:grid-cols-3 xl:grid-cols-6">
      <Kpi label="Production deploys" value={count(k.deploys.value)} delta={signed(k.deploys.delta, "count")} tone={toneOf(k.deploys.delta, false)} hint={`vs the previous ${data.period} days`} />
      <Kpi label="Change failure rate" value={percent(k.change_failure_rate.value)} delta={signed(k.change_failure_rate.delta, "ratio")} tone={toneOf(k.change_failure_rate.delta, true)} hint="Failed or rolled-back deploys" />
      <Kpi label="Lead time (median)" value={formatDuration(k.lead_time.value)} delta={signed(k.lead_time.delta, "duration")} tone={toneOf(k.lead_time.delta, true)} hint="First commit to prod" collecting={waiting} />
      <Kpi label="Time to restore" value={formatDuration(k.time_to_restore.value)} delta={signed(k.time_to_restore.delta, "duration")} tone={toneOf(k.time_to_restore.delta, true)} hint="Failed prod deploy to the next good one" />
      <Kpi label="Open critical and high vulns" value={count(k.open_vulnerabilities.value)} delta={signed(k.open_vulnerabilities.delta, "count")} tone={toneOf(k.open_vulnerabilities.delta, true)} hint="Runtime, in prod" />
      <Kpi label="Apps on the platform" value={`${count(k.apps_on_platform.value)} of ${count(k.apps_on_platform.total)}`} delta={signed(k.apps_on_platform.delta, "count")} hint="With platform.toml" />
    </section>
  );
}

function Weekly({ overview }: { overview: InsightsOverview }) {
  const top = Math.max(1, ...overview.weekly.map((w) => w.success + w.failed));
  return (
    <Section
      title="Production deploys per week"
      className="lg:col-span-2"
      aside={
        <div className="flex gap-4 text-xs text-secondary">
          <span className="inline-flex items-center gap-1.5"><span className="size-2.5 rounded-sm bg-status-run" aria-hidden />Success</span>
          <span className="inline-flex items-center gap-1.5"><span className="size-2.5 rounded-sm bg-status-warn" aria-hidden />Failed or rolled back</span>
        </div>
      }
    >
      <div className="px-5 py-4">
        <div className="flex h-48 items-end gap-1.5">
          {overview.weekly.map((w) => (
            <div key={w.start} title={`Week ${isoWeek(w.start)}: ${w.success} succeeded, ${w.failed} failed`} className="flex h-full min-w-0 flex-1 flex-col justify-end gap-0.5">
              {w.failed > 0 && <div className="rounded-[3px] bg-status-warn" style={{ height: `${(w.failed / top) * 100}%` }} />}
              {w.success > 0 && <div className="rounded-t-[3px] bg-status-run" style={{ height: `${(w.success / top) * 100}%` }} />}
            </div>
          ))}
        </div>
        <div className="mt-2 flex gap-1.5">
          {overview.weekly.map((w) => (
            <span key={w.start} className="min-w-0 flex-1 overflow-hidden text-center text-[9px] text-muted-foreground tabular-nums sm:text-[11px]">W{isoWeek(w.start)}</span>
          ))}
        </div>
      </div>
    </Section>
  );
}

function Item({ tone, title, detail, href }: { tone: "bad" | "warn" | "neutral"; title: string; detail: string; href?: string }) {
  const dot = tone === "bad" ? "bg-status-bad" : tone === "warn" ? "bg-status-warn" : "bg-muted-foreground";
  return (
    <li className="flex gap-3 px-5 py-3">
      <span className={`mt-1.5 size-2.5 shrink-0 rounded-full ${dot}`} aria-hidden />
      <div className="min-w-0">
        {href ? <Link href={href} className="text-sm font-medium hover:underline underline-offset-4">{title}</Link> : <span className="text-sm font-medium">{title}</span>}
        <p className="truncate text-[13px] text-secondary">{detail}</p>
      </div>
    </li>
  );
}

function Attention({ overview }: { overview: InsightsOverview }) {
  const a = overview.attention;
  const items = [
    ...a.overdue_critical.items.map((v) => ({
      key: `v-${v.app_id}-${v.vuln_id ?? v.open_days}`,
      tone: "bad" as const,
      title: `Critical vuln open ${v.open_days} days in ${v.app}`,
      detail: [v.package ? `${v.package} ${(v.versions ?? []).join(", ")}` : null, `past the ${v.sla_days}-day SLA`, v.project].filter(Boolean).join(" · "),
      href: `/projects/${v.project_id}/security`,
    })),
    ...a.stalled_releases.items.map((s) => ({
      key: `s-${s.app_id}`,
      tone: "warn" as const,
      title: `Release of ${s.app} stalled`,
      detail: `Last tag ${s.tag ?? ""} ${s.days_since_tag} days ago, ${s.commits}${s.more ? "+" : ""} commits waiting · over ${a.stalled_releases.days} days`,
      href: `/projects/${s.project_id}/apps/${s.app_id}/releases`,
    })),
    ...a.without_ci.items.map((x) => ({ key: `c-${x.app_id}`, tone: "warn" as const, title: `${x.app} has no CI`, detail: `${x.project} · merges run no checks`, href: `/projects/${x.project_id}/apps/${x.app_id}/settings?tab=ci` })),
    ...a.off_platform.items.map((x) => ({ key: `p-${x.app_id}`, tone: "neutral" as const, title: `${x.app} is not on the platform`, detail: `${x.project} · no platform.toml: open Adoption to install`, href: `/projects/${x.project_id}/adoption` })),
  ];
  const hidden = a.overdue_critical.total - a.overdue_critical.items.length + a.stalled_releases.total - a.stalled_releases.items.length + a.without_ci.total - a.without_ci.items.length + a.off_platform.total - a.off_platform.items.length;
  return (
    <Section title="Needs attention">
      {items.length === 0 ? (
        <p className="px-5 py-6 text-sm text-secondary">Nothing needs attention.</p>
      ) : (
        <ul className="divide-y divide-border-subtle">
          {items.map(({ key, ...rest }) => <Item key={key} {...rest} />)}
          {hidden > 0 && <li className="px-5 py-2 text-[13px] text-secondary">{hidden} more</li>}
        </ul>
      )}
    </Section>
  );
}

function Scorecard({ data, overview, base, period }: { data: Insights; overview: InsightsOverview; base: string; period: Period }) {
  const page = overview.projects;
  const waiting = data.collecting.includes("lead_time");
  return (
    <Section title="Project scorecard" aside={<span className="text-xs text-secondary">Sorted by risk</span>}>
      {page.total === 0 ? (
        <EmptyState icon={Boxes} title="No projects" text="There is no project you can see yet." />
      ) : (
        <div className="overflow-x-auto">
          <Table columns={[{ width: 22 }, { width: 13 }, { width: 8 }, { width: 10 }, { width: 13 }, { width: 12 }, { width: 12 }, { width: 10 }]} className="min-w-[760px]">
            <thead>
              <tr>
                <Th>Project</Th>
                <Th>Health</Th>
                <Th numeric>Apps</Th>
                <Th numeric>Deploys</Th>
                <Th numeric>Change failure</Th>
                <Th numeric>Lead time</Th>
                <Th numeric>Crit. / high</Th>
                <Th numeric>Git-flow</Th>
              </tr>
            </thead>
            <TBody>
              {page.items.map((p) => (
                <Tr key={p.project_id}>
                  <Td><Link href={`/projects/${p.project_id}/insights?tab=overview&period=${period}`} className="font-medium hover:underline underline-offset-4">{p.project}</Link></Td>
                  <Td><Pill tone={HEALTH_TONE[p.health as keyof typeof HEALTH_TONE] ?? "neutral"}>{HEALTH_LABELS[p.health] ?? p.health}</Pill></Td>
                  <Td numeric>{p.apps}</Td>
                  <Td numeric>{p.deploys}</Td>
                  <Td numeric>{percent(p.change_failure_rate)}</Td>
                  <Td numeric>{waiting && p.lead_time === null ? "Collecting" : formatDuration(p.lead_time)}</Td>
                  <Td numeric>{p.critical} / {p.high}</Td>
                  <Td numeric>{percent(p.gitflow)}</Td>
                </Tr>
              ))}
            </TBody>
          </Table>
        </div>
      )}
      <Pager base={base} tab="overview" period={period} page={page.page} perPage={page.per_page} total={page.total} />
    </Section>
  );
}

export function OverviewView({ data, base, period }: { data: Insights; base: string; period: Period }) {
  const overview = data.overview;
  if (!overview) return null;
  return (
    <div className="space-y-5">
      <Kpis data={data} overview={overview} />
      <div className="grid gap-5 lg:grid-cols-3">
        <Weekly overview={overview} />
        <Attention overview={overview} />
      </div>
      <Scorecard data={data} overview={overview} base={base} period={period} />
      <p className="text-xs text-muted-foreground">Sources: deployments, releases, CI runs, Security findings, the git-flow rules and Adoption.</p>
    </div>
  );
}
