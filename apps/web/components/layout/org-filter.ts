import type { Org } from "@/lib/types";

export const INPUT = -1;

export function sortOrgs(orgs: Org[]): Org[] {
  return [...orgs].sort((a, b) => a.name.localeCompare(b.name, undefined, { sensitivity: "base" }));
}

export function filterOrgs(orgs: Org[], query: string): Org[] {
  const needle = query.trim().toLowerCase();
  const sorted = sortOrgs(orgs);

  if (!needle) return sorted;

  return sorted.filter((o) => o.name.toLowerCase().includes(needle) || o.slug.toLowerCase().includes(needle));
}

export function moveIndex(current: number, key: "ArrowDown" | "ArrowUp", length: number): number {
  if (length === 0) return INPUT;

  if (key === "ArrowDown") return Math.min(current + 1, length - 1);

  return Math.max(current - 1, INPUT);
}

export function initials(name: string): string {
  const words = name.trim().split(/\s+/).filter(Boolean);

  if (words.length === 0) return "?";

  if (words.length === 1) return words[0].slice(0, 2).toUpperCase();

  return (words[0][0] + words[1][0]).toUpperCase();
}
