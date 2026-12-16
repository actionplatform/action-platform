import type { CiState } from "@/lib/ci";
import type { DashboardEvent } from "@/lib/insights";
import type { Protection } from "@/lib/protection";
import type { StoredPullRequest } from "@/lib/pull-requests";
import type { ApprovalPolicies, BackMergeRow, ChangeRunList, FreezeList, FreezeRow, ScopeHealthRow } from "@/lib/v1";
import { BackMergeBanner, CurrentBranchCard, OpenedBanner } from "@/features/activity";
import { ChangeRunCard, needsAttention } from "@/features/configuration";
import { ACTIVITY_SHOWN, ActivityPanel, type AppView, deployApprovalsOf, freezeOnNow, freezesReaching, LiveHealthPanel, ReadinessPanel, recentActivity, wallClock } from "@/features/projects";
import type { Scope } from "@/lib/scope-kinds";
import { scopesOf } from "@/lib/scopes";

export async function ChangeRunSlot({ view, runs }: { view: AppView; runs: Promise<ChangeRunList | null> }) {
  const run = (await runs)?.items[0] ?? null;
  return run && needsAttention(run) &&<div className="mt-4"><ChangeRunCard projectId={view.projectId} appId={view.appId} can={view.can} run={run} /></div>;
}

export async function BackMergeSlot({ row }: { row: Promise<BackMergeRow | null> }) {
  const found = await row;
  return found && <div className="mt-4"><BackMergeBanner row={found} /></div>;
}

export async function OpenedSlot({ view, number, pulls }: { view: AppView; number: string; pulls: Promise<StoredPullRequest[]> }) {
  const highlighted = (await pulls).find((p) => String(p.number) === number);
  return <div className="mt-4"><OpenedBanner number={Number(number)} url={highlighted?.url ?? null} branch={highlighted?.head ?? view.branch} base={highlighted?.base ?? "main"} /></div>;
}

export async function CurrentBranchSlot({ view, ci, pulls, newHref, ciSettingsHref }: { view: AppView; ci: Promise<CiState | null>; pulls: Promise<StoredPullRequest[]>; newHref: string; ciSettingsHref: string }) {
  const [state, found] = await Promise.all([ci, pulls]);
  return <CurrentBranchCard view={view} ci={state} pulls={found} newHref={newHref} ciSettingsHref={ciSettingsHref} />;
}

export async function ActivitySlot({ events, base }: { events: Promise<DashboardEvent[][] | null>; base: string }) {
  const found = await events;
  return found && <ActivityPanel events={recentActivity(found, ACTIVITY_SHOWN)} base={base} />;
}

export async function LiveHealthSlot({ rows, base }: { rows: Promise<ScopeHealthRow[] | null>; base: string }) {
  const found = await rows;
  return found && <LiveHealthPanel rows={found} base={base} />;
}

export async function ReadinessSlot({ view, protection, policy, freezes, settingsHref }: { view: AppView; protection: Promise<Protection | null>; policy: Promise<ApprovalPolicies | null>; freezes: Promise<FreezeList | null>; settingsHref: string }) {
  const [rules, approvals, windows, scopes] = await Promise.all([protection, policy, freezes, scopesOf(view.projectId, view.appId).catch(() => ({ items: [] }))]);
  const now = windows ? wallClock(new Date(), windows.timezone) : "";
  const data = { protection: rules, approvals: approvals ? deployApprovalsOf(approvals) : null, freezes: windows ? { items: freezesReaching(windows.items, view.projectId, view.appId, now), timezone: windows.timezone, now } : null };
  return <ReadinessPanel data={data} settingsHref={settingsHref} policiesHref={`/policies?project=${view.projectId}`} calendarHref="/calendar" requestHref={view.can["app.release"] ? requestHrefOf(view, scopes.items, data.freezes?.items ?? [], now) : null} />;
}

function requestHrefOf(view: AppView, scopes: Scope[], freezes: FreezeRow[], now: string): string {
  const held = new Set(freezes.filter((f) => freezeOnNow(f, now)).flatMap((f) => f.criticalities));
  const scope = scopes.find((s) => held.has(s.criticality));
  return `/projects/${view.projectId}/apps/${view.appId}/deployments/new${scope ? `?scope=${encodeURIComponent(scope.name)}` : ""}`;
}
