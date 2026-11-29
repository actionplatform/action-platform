import type { DeploymentsRow } from "@/lib/v1";

type TargetSpec = { name?: string; kind?: string; stages?: string[] };

export function targetNamesOf(deploy: Record<string, unknown>, stage: string | null = null): string[] {
  const names: string[] = [];
  if (typeof deploy.target === "string") names.push(deploy.target);
  for (const t of Array.isArray(deploy.targets) ? (deploy.targets as TargetSpec[]) : []) {
    const name = t.name ?? t.kind;
    if (name && (stage === null || !t.stages?.length || t.stages.includes(stage))) names.push(name);
  }
  return names;
}

export function targetsOf(deploy: Record<string, unknown>, stage: string | null = null): string | null {
  const names = targetNamesOf(deploy, stage);
  return names.length ? names.join(", ") : null;
}

export type RollbackPair = { target: string; stage: string | null; version: string };

const SHIPPED = new Set(["verified", "success"]);

export function rollbackPairs(found: DeploymentsRow | null): RollbackPair[] {
  if (!found) return [];
  const pairs = new Map<string, RollbackPair>();
  for (const d of found.deployments) {
    if (!SHIPPED.has(d.status)) continue;
    const key = `${d.target}\u0000${d.stage ?? ""}`;
    if (!pairs.has(key)) pairs.set(key, { target: d.target, stage: d.stage ?? null, version: d.version });
  }
  const order = new Map(found.targets.map((t, i) => [t.name, i]));
  return [...pairs.values()].sort((a, b) => (order.get(a.target) ?? 99) - (order.get(b.target) ?? 99) || (a.stage ?? "").localeCompare(b.stage ?? ""));
}
