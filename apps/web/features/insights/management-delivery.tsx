import Link from "next/link";
import { Table, TBody, Td, Th, Tr } from "@/components/ui/table";
import type { Insights, InsightsDelivery } from "@/lib/insights";
import { formatDuration } from "@/lib/time";
import { ciLabel, milliseconds, percent, perDay, shortDate, TIER_LABELS } from "./management-format";
import { collectingText, Meter, Pager, Pill, Section, Sparkline } from "./management-parts";
import type { Period } from "./management-url";

const TIER_TONE = { elite: "ok", high: "run", medium: "warn", low: "bad" } as const;

type Dora = InsightsDelivery["dora"]["lead_time"];

function DoraCard({ label, hint, metric, value, tone, collecting }: { label: string; hint: string; metric: Dora; value: string; tone: "run" | "warn"; collecting?: string | null }) {
  return (
    <div className="flex flex-col gap-3 rounded-[10px] border border-border bg-surface p-4">
      <div className="flex items-center justify-between gap-2">
        <span className="text-[13px] text-secondary">{label}</span>
        {metric.tier && <Pill tone={TIER_TONE[metric.tier as keyof typeof TIER_TONE] ?? "neutral"}>{TIER_LABELS[metric.tier] ?? metric.tier}</Pill>}
      </div>
      {collecting ? <span className="text-sm text-secondary">{collecting}</span> : <span className="text-[28px] font-semibold leading-none tabular-nums">{value}</span>}
      <Sparkline values={metric.weeks.map((w) => w.value)} label={`${label}, last 12 weeks`} tone={tone} />
      <span className="text-xs text-muted-foreground">{hint}</span>
    </div>
  );
}

const STAGES = [
  { id: "code_to_pr", label: "Code to PR opened", color: "bg-status-run" },
  { id: "review_wait", label: "PR waiting for review", color: "bg-status-warn" },
  { id: "ci_and_merge", label: "CI and merge", color: "bg-muted-foreground" },
  { id: "merge_to_prod", label: "Merge to prod deploy", color: "bg-status-ok" },
] as const;

function Stages({ data, delivery }: { data: Insights; delivery: InsightsDelivery }) {
  const values = STAGES.map((s) => delivery.stages[s.id] ?? null);
  const total = values.reduce<number>((sum, v) => sum + (v ?? 0), 0);
  const slowest = total ? STAGES[values.indexOf(Math.max(...values.map((v) => v ?? 0)))] : null;
  return (
    <Section title="Where lead time goes" description="Median per stage, from first commit to prod deploy.">
      {data.collecting.includes("stages") ? (
        <p className="px-5 py-6 text-sm text-secondary">{collectingText(data.collecting_since)}</p>
      ) : (
        <div className="space-y-4 px-5 py-4">
          {total > 0 && (
            <div className="flex h-3 overflow-hidden rounded-full" aria-hidden>
              {STAGES.map((s, i) => (values[i] ? <div key={s.id} className={s.color} style={{ width: `${((values[i] ?? 0) / total) * 100}%` }} /> : null))}
            </div>
          )}
          <ul className="space-y-2">
            {STAGES.map((s, i) => (
              <li key={s.id} className="flex items-center gap-3 text-sm">
                <span className={`size-2.5 shrink-0 rounded-sm ${s.color}`} aria-hidden />
                <span className="flex-1 text-secondary">{s.label}</span>
                <span className="tabular-nums">{formatDuration(values[i])}</span>
              </li>
            ))}
          </ul>
          {slowest && total > 0 && <p className="text-[13px] text-secondary">Biggest share: {slowest.label.toLowerCase()} ({Math.round(((delivery.stages[slowest.id] ?? 0) / total) * 100)}% of the time).</p>}
        </div>
      )}
    </Section>
  );
}

function Cadence({ data, delivery }: { data: Insights; delivery: InsightsDelivery }) {
  const end = new Date(data.end).getTime();
  const start = end - 12 * 7 * 86400000;
  return (
    <Section title="Release cadence" description="Each dot is a release in the last 12 weeks.">
      {delivery.cadence.length === 0 ? (
        <p className="px-5 py-6 text-sm text-secondary">No project yet.</p>
      ) : (
        <ul className="space-y-3 px-5 py-4">
          {delivery.cadence.map((c) => (
            <li key={c.project_id} className="grid grid-cols-[minmax(0,9rem)_1fr_auto] items-center gap-3 text-sm">
              <span className="truncate">{c.project}</span>
              <div className="relative h-4 border-b border-border-subtle">
                {c.releases.map((r) => (
                  <span
                    key={`${r.app}-${r.tag}`}
                    title={`${r.app} ${r.tag} · ${shortDate(r.at)}`}
                    className="absolute top-0.5 size-3 -translate-x-1/2 rounded-full border-2 border-surface bg-status-run"
                    style={{ left: `${Math.min(100, Math.max(0, ((new Date(r.at).getTime() - start) / (end - start)) * 100))}%` }}
                  />
                ))}
              </div>
              <span className="text-xs text-secondary tabular-nums">{c.count} {c.count === 1 ? "release" : "releases"}</span>
            </li>
          ))}
        </ul>
      )}
    </Section>
  );
}

function Ci({ delivery, base, period }: { delivery: InsightsDelivery; base: string; period: Period }) {
  const page = delivery.ci;
  return (
    <Section title="CI health" description="Runs per app in the period.">
      <div className="overflow-x-auto">
        <Table columns={[{ width: 22 }, { width: 16 }, { width: 20 }, { width: 14 }, { width: 14 }, { width: 14 }]} className="min-w-[720px]">
          <thead>
            <tr>
              <Th>App</Th>
              <Th>CI</Th>
              <Th>Success rate</Th>
              <Th numeric>Median duration</Th>
              <Th numeric>Default branch red</Th>
              <Th numeric>Open PRs</Th>
            </tr>
          </thead>
          <TBody>
            {page.items.map((r) => (
              <Tr key={r.app_id}>
                <Td>
                  <Link href={`/projects/${r.project_id}/apps/${r.app_id}/pipelines`} className="font-medium hover:underline underline-offset-4">{r.app}</Link>
                  <span className="ml-2 text-xs text-secondary">{r.project}</span>
                </Td>
                <Td className="text-secondary">{ciLabel(r.ci)}</Td>
                <Td>
                  {r.success_rate === null || r.success_rate === undefined ? (
                    <span className="text-secondary">{r.ci ? "No runs" : "No checks"}</span>
                  ) : (
                    <div className="flex items-center gap-2">
                      <div className="w-20"><Meter ratio={r.success_rate} label={`${r.app} success rate`} tone={r.success_rate >= 0.95 ? "neutral" : "warn"} /></div>
                      <span className="tabular-nums">{percent(r.success_rate)}</span>
                    </div>
                  )}
                </Td>
                <Td numeric>{milliseconds(r.median_duration_ms)}</Td>
                <Td numeric>{r.runs ? `${r.default_branch_red} ${r.default_branch_red === 1 ? "time" : "times"}` : "—"}</Td>
                <Td numeric>{r.open_pull_requests}</Td>
              </Tr>
            ))}
          </TBody>
        </Table>
      </div>
      <Pager base={base} tab="delivery" period={period} page={page.page} perPage={page.per_page} total={page.total} />
    </Section>
  );
}

export function DeliveryView({ data, base, period }: { data: Insights; base: string; period: Period }) {
  const delivery = data.delivery;
  if (!delivery) return null;
  const d = delivery.dora;
  const waiting = data.collecting.includes("lead_time") ? collectingText(data.collecting_since) : null;
  return (
    <div className="space-y-5">
      <section aria-label="DORA metrics" className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        <DoraCard label="Deploy frequency" hint="Prod deploys" metric={d.deploy_frequency} value={perDay(d.deploy_frequency.value)} tone="run" />
        <DoraCard label="Lead time for changes" hint="Median, first commit to prod" metric={d.lead_time} value={formatDuration(d.lead_time.value)} tone="run" collecting={waiting} />
        <DoraCard label="Change failure rate" hint="Failed or rolled-back deploys" metric={d.change_failure_rate} value={percent(d.change_failure_rate.value)} tone="warn" />
        <DoraCard label="Time to restore" hint="Failed prod deploy to the next good one" metric={d.time_to_restore} value={formatDuration(d.time_to_restore.value)} tone="warn" />
      </section>
      <div className="grid gap-5 lg:grid-cols-2">
        <Stages data={data} delivery={delivery} />
        <Cadence data={data} delivery={delivery} />
      </div>
      <Ci delivery={delivery} base={base} period={period} />
    </div>
  );
}
