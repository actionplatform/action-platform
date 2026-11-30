export type ForceState = { tag: string; stage: string; blocked: boolean; frozen: boolean; canForce: boolean; force: boolean; reason: string };

export const FREEZE_CHECK = "scope.freeze";

export function forceBlocker({ tag, stage, blocked, frozen, canForce, force, reason }: ForceState): string | null {
  if (!blocked) return null;
  if (frozen) return `${tag} is not deployable to ${stage}: a freeze holds it. Deploy once the freeze lifts, or ship a hotfix release: it waits for an approval.`;
  if (!force) return canForce ? `${tag} is not deployable to ${stage}: fix the checks below, re-check on the release page, or deploy anyway.` : `${tag} is not deployable to ${stage}: fix the checks below and re-check on the release page. Only a maintainer, an admin or an owner can deploy anyway.`;
  if (!canForce) return `${tag} is not deployable to ${stage}: only a maintainer, an admin or an owner can deploy anyway.`;
  if (!reason.trim()) return "Say why you deploy past the failed checks.";
  return null;
}
