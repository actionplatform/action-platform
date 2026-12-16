import { Boxes, FileBox, Sparkles } from "lucide-react";
import type { LucideIcon } from "lucide-react";
import type { HubItemRow, HubKind, HubScope } from "@/lib/api/hub";

export const MAX_PACKAGE_BYTES = 8 * 1024 * 1024;

export const EXPORT_ONLY_TARGETS = ["chatgpt"];

export type KindTab = HubKind | "all";
export type SortKey = "score-desc" | "score-asc" | "name";
export type Band = "excellent" | "good" | "low";

export const KIND_TABS: { id: KindTab; label: string }[] = [
  { id: "all", label: "All" },
  { id: "skill", label: "Skills" },
  { id: "plugin", label: "Plugins" },
  { id: "asset", label: "Assets" },
];

export const KIND_LABEL: Record<HubKind, string> = { skill: "Skill", plugin: "Plugin", asset: "Asset" };

export const KIND_ICON: Record<HubKind, LucideIcon> = { skill: Sparkles, plugin: Boxes, asset: FileBox };

export const SCOPE_LABEL: Record<HubScope, string> = { organization: "Organization", project: "Project", app: "App", official: "Official" };

export const SORTS: { id: SortKey; label: string }[] = [
  { id: "score-desc", label: "Score, highest first" },
  { id: "score-asc", label: "Score, lowest first" },
  { id: "name", label: "Name" },
];

export function bandOf(score: number | null | undefined): Band | null {
  if (score === null || score === undefined) return null;

  if (score >= 90) return "excellent";

  if (score >= 70) return "good";

  return "low";
}

export const BAND_LABEL: Record<Band, string> = { excellent: "Excellent", good: "Good", low: "Low" };

export function isExportOnly(targets: string[]): boolean {
  return targets.length > 0 && targets.every((t) => EXPORT_ONLY_TARGETS.includes(t));
}

export function actionLabel(targets: string[]): "Install" | "Export" {
  return isExportOnly(targets) ? "Export" : "Install";
}

export type Filters = { kind: KindTab; q: string; scope: HubScope | "all"; target: string };

export function filterItems(items: HubItemRow[], { kind, q, scope, target }: Filters): HubItemRow[] {
  const needle = q.trim().toLowerCase();

  return items.filter((item) => {
    if (kind !== "all" && item.kind !== kind) return false;

    if (scope !== "all" && item.scope !== scope) return false;

    if (target !== "all" && !item.targets.includes(target)) return false;

    if (!needle) return true;

    return [item.name, item.slug, item.description, ...item.tags].some((s) => s.toLowerCase().includes(needle));
  });
}

export function sortItems(items: HubItemRow[], sort: SortKey): HubItemRow[] {
  const byName = (a: HubItemRow, b: HubItemRow) => a.name.localeCompare(b.name);
  const rank = (item: HubItemRow) => item.quality_score ?? -1;

  if (sort === "name") return [...items].sort(byName);

  const direction = sort === "score-desc" ? -1 : 1;

  return [...items].sort((a, b) => direction * (rank(a) - rank(b)) || byName(a, b));
}

export function countByKind(items: HubItemRow[]): Record<KindTab, number> {
  const counts: Record<KindTab, number> = { all: items.length, skill: 0, plugin: 0, asset: 0 };

  for (const item of items) counts[item.kind] += 1;

  return counts;
}

export function targetsOf(items: HubItemRow[]): string[] {
  return [...new Set(items.flatMap((i) => i.targets))].sort();
}

export function scopesOf(items: HubItemRow[]): HubScope[] {
  const present = new Set(items.map((i) => i.scope));

  return (["organization", "project", "app"] as const).filter((s) => present.has(s));
}

export function versionLabel(version: string | null | undefined): string {
  if (!version) return "no version";

  return version.startsWith("v") ? version : `v${version}`;
}

export function listTitle(kind: KindTab): string {
  if (kind === "all") return "All packages";

  return KIND_TABS.find((t) => t.id === kind)?.label ?? "All packages";
}

export type Finding = { rule: string; severity: string; weight: number; message: string; fix: string; detail: string };

export type QualityReport = {
  score: number;
  band: string;
  minimum: number;
  accepted: boolean;
  findings: Finding[];
  hardFailures: Finding[];
};

function findingsOf(raw: unknown): Finding[] {
  if (!Array.isArray(raw)) return [];

  return raw.map((f) => ({
    rule: String(f?.rule ?? ""),
    severity: String(f?.severity ?? "soft"),
    weight: Number(f?.weight ?? 0),
    message: String(f?.message ?? ""),
    fix: String(f?.fix ?? ""),
    detail: String(f?.detail ?? ""),
  }));
}

export function parseReport(raw: Record<string, unknown> | null | undefined): QualityReport | null {
  if (!raw || typeof raw.score !== "number") return null;

  return {
    score: raw.score,
    band: String(raw.band ?? ""),
    minimum: Number(raw.minimum ?? 0),
    accepted: raw.accepted !== false,
    findings: findingsOf(raw.findings),
    hardFailures: findingsOf(raw.hard_failures),
  };
}

export function formatSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;

  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;

  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

export function slugOf(name: string): string {
  return name.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "").slice(0, 64);
}
