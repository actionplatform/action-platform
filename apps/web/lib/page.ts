export type PageQuery = { page: number; per: number };
export type Paged<T> = { items: T[]; total: number; page: number; per: number };

export const DEFAULT_PER = 10;
export const CARD_PER = 9;
export const CARD_PER_PAGE = [9, 18, 27, 54] as const;

export function paginate<T>(items: T[], { page, per }: PageQuery): Paged<T> {
  const start = (page - 1) * per;
  return { items: items.slice(start, start + per), total: items.length, page, per };
}

export function clampPage(query: PageQuery, total: number): PageQuery {
  const last = Math.max(1, Math.ceil(total / query.per));

  return { page: Math.min(query.page, last), per: query.per };
}

export function pageQuery(params: Record<string, string | string[] | undefined>, key = "", fallback = DEFAULT_PER): PageQuery {
  const pageKey = key ? `${key}_page` : "page";
  const perKey = key ? `${key}_per` : "per";
  const one = (v: string | string[] | undefined) => (Array.isArray(v) ? v[0] : v);
  const page = Math.max(1, Number(one(params[pageKey])) || 1);
  const per = Math.max(1, Math.min(100, Number(one(params[perKey])) || fallback));
  return { page, per };
}
