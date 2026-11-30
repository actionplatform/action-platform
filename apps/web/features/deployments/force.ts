export type ForceState = { tag: string; stage: string; blocked: boolean; frozen: boolean; canForce: boolean; force: boolean; reason: string };

export const FREEZE_CHECK = "scope.freeze";

export function forceBlocker({ tag, stage, blocked, frozen, canForce, force, reason }: ForceState): string | null {
  if (!blocked) return null;
  if (frozen) return `${tag} is not deployable to ${stage}: a freeze holds it. Only a hotfix release can ask for an approval during a freeze: cut one from a hotfix/* branch, or deploy once the freeze lifts.`;
  if (!force) return canForce ? `${tag} is not deployable to ${stage}: fix the checks below, re-check on the release page, or deploy anyway.` : `${tag} is not deployable to ${stage}: fix the checks below and re-check on the release page. Only a maintainer, an admin or an owner can deploy anyway.`;
  if (!canForce) return `${tag} is not deployable to ${stage}: only a maintainer, an admin or an owner can deploy anyway.`;
  if (!reason.trim()) return "Say why you deploy past the failed checks.";
  return null;
}
