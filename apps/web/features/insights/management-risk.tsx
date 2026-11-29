import Link from "next/link";
import { Table, TBody, Td, Th, Tr } from "@/components/ui/table";
import type { Insights, InsightsGovernance, InsightsRisk } from "@/lib/insights";
import { percent, SEVERITY_LABELS, STATE_LABELS } from "./management-format";
import { collectingText, Meter, Pager, Pill, Section } from "./management-parts";
import type { Period } from "./management-url";

const SEVERITY_TONE = { critical: "bad", high: "warn", medium: "neutral", low: "neutral" } as const;
const SEVERITIES = ["critical", "high", "medium", "low"] as const;

function Severity({ risk }: { risk: InsightsRisk }) {
  return (
    <section aria-label="Vulnerabilities in prod by severity" className="grid grid-cols-2 gap-3 md:grid-cols-4">
      {SEVERITIES.map((s) => (
        <div key={s} className="flex flex-col gap-2 rounded-[10px] border border-border bg-surface p-4">
          <Pill tone={SEVERITY_TONE[s]}>{SEVERITY_LABELS[s]}</Pill>
          <span className="text-[28px] font-semibold leading-none tabular-nums">{risk.severity[s] ?? 0}</span>
          <span className="text-xs text-muted-foreground">Open in prod, runtime</span>
        </div>
      ))}
    </section>
  );
}

function Sla({ risk }: { risk: InsightsRisk }) {
  const top = Math.max(1, ...risk.aging.map((a) => a.count));
  return (
    <Section title="Fix deadline (SLA)" description="Critical in 7 days, high in 30. Fixed means the tag with the fix is deployed to prod.">
      <div className="space-y-4 px-5 py-4">
        {risk.sla.map((s) => (
          <div key={s.severity} className="space-y-1.5">
            <div className="flex items-baseline justify-between gap-3 text-sm">
              <span>{SEVERITY_LABELS[s.severity] ?? s.severity} fixed within {s.days} days</span>
              <span className="tabular-nums text-secondary">{s.fixed ? `${s.within} of ${s.fixed} · ${percent(s.within / s.fixed)}` : "None fixed in the period"}</span>
            </div>
            <Meter ratio={s.fixed ? s.within / s.fixed : 0} label={`${s.severity} fixed within SLA`} />
            <p className="text-xs text-secondary">{s.open} open · {s.overdue} past the deadline</p>
          </div>
        ))}
        <div>
          <h3 className="mb-2 text-[13px] font-medium">Age of open vulns</h3>
          <div className="flex h-24 items-end gap-3">
            {risk.aging.map((a) => (
              <div key={a.bucket} className="flex flex-1 flex-col items-center gap-1">
                <span className="text-xs tabular-nums">{a.count}</span>
                <div className={`w-full max-w-14 rounded-t-[3px] ${a.bucket === "0-7" ? "bg-status-run" : "bg-status-warn"}`} style={{ height: `${Math.max(4, (a.count / top) * 64)}px` }} />
                <span className="text-[11px] text-secondary">{a.bucket.replace("-", "–")} days</span>
              </div>
            ))}
          </div>
        </div>
      </div>
    </Section>
  );
}

function Vulnerabilities({ risk, base, period }: { risk: InsightsRisk; base: string; period: Period }) {
  const page = risk.vulnerabilities;
  const packages = page.items.some((v) => v.package);
  return (
    <Section title="Critical and high in prod" description={<>Runtime dependencies only, in the version prod runs.{page.redacted && <span className="block">Package and version are hidden for viewers.</span>}</>}>
      {page.total === 0 ? (
        <p className="px-5 py-6 text-sm text-secondary">No critical or high vulnerability in prod.</p>
      ) : (
        <div className="overflow-x-auto">
          <Table columns={packages ? [{ width: 24 }, { width: 28 }, { width: 14 }, { width: 12 }, { width: 22 }] : [{ width: 34 }, { width: 18 }, { width: 18 }, { width: 30 }]} className="min-w-[640px]">
            <thead>
              <tr>
                <Th>App</Th>
                {packages && <Th>Package</Th>}
                <Th>Severity</Th>
                <Th numeric>Open for</Th>
                <Th>State</Th>
              </tr>
            </thead>
            <TBody>
              {page.items.map((v, i) => (
                <Tr key={`${v.app_id}-${v.vuln_id ?? i}`}>
                  <Td>
                    <Link href={`/projects/${v.project_id}/security`} className="font-medium hover:underline underline-offset-4">{v.app}</Link>
                    <span className="ml-2 text-xs text-secondary">{v.project}</span>
                  </Td>
                  {packages && <Td className="font-mono text-[13px]">{v.package ? `${v.package} ${(v.versions ?? []).join(", ")}` : "—"}</Td>}
                  <Td><Pill tone={SEVERITY_TONE[v.severity as keyof typeof SEVERITY_TONE] ?? "neutral"}>{SEVERITY_LABELS[v.severity] ?? v.severity}</Pill></Td>
                  <Td numeric>{v.open_days} {v.open_days === 1 ? "day" : "days"}</Td>
                  <Td className={v.state === "overdue" ? "text-status-bad" : "text-secondary"}>{v.state ? STATE_LABELS[v.state] ?? v.state : v.overdue ? STATE_LABELS.overdue : "—"}</Td>
                </Tr>
              ))}
            </TBody>
          </Table>
        </div>
      )}
      <Pager base={base} tab="risk" period={period} page={page.page} perPage={page.per_page} total={page.total} />
    </Section>
  );
}

const GOVERNANCE = [
  { id: "on_platform", label: "Apps on the platform", hint: "With platform.toml", apps: true },
  { id: "protected_branch", label: "Protected default branch", hint: "Direct pushes blocked on the host", apps: true },
  { id: "conventional_commits", label: "Conventional commits", hint: "Commits in the period", apps: false },
  { id: "with_ci", label: "Apps with CI", hint: "A pipeline builds every change", apps: true },
  { id: "deploy_by_tag", label: "Deploy only by tag", hint: "Prod deploys of a release", apps: false },
  { id: "reviewed", label: "PRs with review", hint: "Merges with at least one approval", apps: false },
] as const;

function Governance({ data, governance }: { data: Insights; governance: InsightsGovernance }) {
  return (
    <Section title="Process and governance" description="How much of the work follows the rules the organization set.">
      <div className="grid gap-x-6 gap-y-5 px-5 py-4 sm:grid-cols-2 lg:grid-cols-3">
        {GOVERNANCE.map((g) => {
          const part = governance[g.id];
          const waiting = g.id === "reviewed" && data.collecting.includes("reviewed");
          return (
            <div key={g.id} className="space-y-1.5">
              <div className="flex items-baseline justify-between gap-3 text-sm">
                <span>{g.label}</span>
                <span className="tabular-nums text-secondary">{waiting ? collectingText(data.collecting_since) : g.apps ? `${part.count} of ${part.total}` : percent(part.share)}</span>
              </div>
              <Meter ratio={waiting ? 0 : part.share} label={g.label} tone={(part.share ?? 0) >= 0.9 ? "neutral" : "warn"} />
              <span className="text-xs text-muted-foreground">{g.hint}</span>
            </div>
          );
        })}
      </div>
    </Section>
  );
}

function ByTeam({ risk }: { risk: InsightsRisk }) {
  if (!risk.by_team) return null;
  return (
    <Section title="Governance by team" description="Only owners and admins compare teams.">
      <div className="overflow-x-auto">
        <Table columns={[{ width: 22 }, { width: 13 }, { width: 13 }, { width: 13 }, { width: 13 }, { width: 13 }, { width: 13 }]} className="min-w-[760px]">
          <thead>
            <tr>
              <Th>Team</Th>
              {GOVERNANCE.map((g) => <Th key={g.id} numeric>{g.label}</Th>)}
            </tr>
          </thead>
          <TBody>
            {risk.by_team.map((t) => (
              <Tr key={t.team_id ?? "none"}>
                <Td className="font-medium">{t.team ?? "No team"}<span className="ml-2 text-xs text-secondary">{t.projects} {t.projects === 1 ? "project" : "projects"}</span></Td>
                {GOVERNANCE.map((g) => <Td key={g.id} numeric>{percent(t[g.id].share)}</Td>)}
              </Tr>
            ))}
          </TBody>
        </Table>
      </div>
    </Section>
  );
}

export function RiskView({ data, base, period }: { data: Insights; base: string; period: Period }) {
  const risk = data.risk;
  if (!risk) return null;
  return (
    <div className="space-y-5">
      <Severity risk={risk} />
      <div className="grid gap-5 lg:grid-cols-[2fr_3fr]">
        <Sla risk={risk} />
        <Vulnerabilities risk={risk} base={base} period={period} />
      </div>
      <Governance data={data} governance={risk.governance} />
      <ByTeam risk={risk} />
    </div>
  );
}
