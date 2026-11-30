export const SEARCH_KEY = "q";

export function searchQuery(params: Record<string, string | string[] | undefined>): string {
  const v = params[SEARCH_KEY];
  return ((Array.isArray(v) ? v[0] : v) ?? "").trim();
}

export function filterApps<T>(items: T[], query: string, fields: (item: T) => (string | null | undefined)[]): T[] {
  const q = query.trim().toLowerCase();
  if (!q) return items;
  return items.filter((item) => fields(item).some((f) => !!f && f.toLowerCase().includes(q)));
}
