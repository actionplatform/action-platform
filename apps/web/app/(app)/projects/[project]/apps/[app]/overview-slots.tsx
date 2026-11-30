import type { CiState } from "@/lib/ci";
import type { Protection } from "@/lib/protection";
import type { StoredPullRequest } from "@/lib/pull-requests";
import type { BackMergeRow, ChangeRunList } from "@/lib/v1";
import { BackMergeBanner, CurrentBranchCard, OpenedBanner } from "@/features/activity";
import { ChangeRunCard, needsAttention } from "@/features/configuration";
import type { AppView } from "@/features/projects";
import { ProtectionSummary } from "@/features/protection";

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

export async function ProtectionSlot({ protection, settingsHref }: { protection: Promise<Protection | null>; settingsHref: string }) {
  return <ProtectionSummary protection={await protection} settingsHref={settingsHref} />;
}
