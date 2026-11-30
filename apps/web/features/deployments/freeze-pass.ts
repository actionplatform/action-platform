import type { ReadinessCheck } from "@/lib/releases";
import type { Criticality } from "@/lib/scope-kinds";
import type { ApprovalProjectPreview } from "@/lib/v1";
import { FREEZE_CHECK } from "./force";

export type FreezePass = "open" | "hotfix" | "frozen";

export const DEPLOY_ACTION: Record<Criticality, string> = {
  test: "deploy_test_low",
  low: "deploy_test_low",
  medium: "deploy_high_medium",
  high: "deploy_high_medium",
  critical: "deploy_critical",
};

export function freezePassOf(checks: Pick<ReadinessCheck, "id" | "ok" | "severity">[] | null | undefined): FreezePass {
  const found = (checks ?? []).find((c) => c.id === FREEZE_CHECK && !c.ok);
  if (!found) return "open";
  return found.severity === "warning" ? "hotfix" : "frozen";
}

export function approverGap(preview: ApprovalProjectPreview | null, criticality: string | null | undefined): string | null {
  if (!preview || !criticality) return null;
  const action = preview.actions.find((a) => a.action === DEPLOY_ACTION[criticality as Criticality]);
  if (!action || action.count > 0) return null;
  const why = action.warnings.map((w) => w.message).filter(Boolean).join(" ");
  return `No approver resolves for this scope, so the request would stay blocked until it expires.${why ? ` ${why}` : ""} Fix the approval policy first.`;
}

export function requestBlocker({ canRelease, gap, reason }: { canRelease: boolean; gap: string | null; reason: string }): string | null {
  if (!canRelease) return "Your role cannot deploy, so it cannot ask for an approval either.";
  if (gap) return gap;
  if (!reason.trim()) return "Say why this hotfix ships during the freeze: the approvers read it.";
  return null;
}
