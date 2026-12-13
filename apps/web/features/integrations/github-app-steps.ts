import type { Owner } from "@/lib/host-access";

export type SetupStep = 1 | 2 | 3 | 4;

export type SetupState = { step: SetupStep; complete: boolean; pending: Owner[]; suspended: Owner[]; installed: Owner[] };

const INSTALLED = new Set(["installed_all", "installed_selected"]);

export function setupState(hasApp: boolean, installations: Owner[]): SetupState {
  const pending = installations.filter((i) => i.status === "permissions_pending");
  const suspended = installations.filter((i) => i.status === "suspended");
  const installed = installations.filter((i) => INSTALLED.has(i.status ?? ""));

  if (!hasApp) return { step: 1, complete: false, pending, suspended, installed };

  if (installations.length === 0) return { step: 2, complete: false, pending, suspended, installed };

  if (pending.length > 0 || suspended.length > 0) return { step: 3, complete: false, pending, suspended, installed };

  return { step: 4, complete: installed.length > 0, pending, suspended, installed };
}

export function pollDelay(elapsedMs: number): number | null {
  if (elapsedMs >= 10 * 60_000) return null;

  return elapsedMs >= 2 * 60_000 ? 30_000 : 5_000;
}

export function missingPermissions(i: Owner): string[] {
  const kept: [string, string][] = [["administration", i.administration], ["contents", i.contents], ["actions", i.actions]];

  return kept.filter(([, level]) => level !== "write").map(([name]) => name);
}
