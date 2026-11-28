import { client, unwrap } from "@/lib/api";
import type { AppSecurity, Filter, Report, RiskInput, TrendWeek } from "./types";

type Reply = { data?: unknown; error?: unknown; response: Response };
type Http = {
  GET: (path: string, init: unknown) => Promise<Reply>;
  POST: (path: string, init: unknown) => Promise<Reply>;
};

const http = client as unknown as Http;
const BASE = "/api/v1/projects/{project_id}/security";

function at(projectId: string, query: Record<string, string | number> = {}) {
  return { params: { path: { project_id: projectId }, query } };
}

export const security = {
  report: async (projectId: string, filter: Filter, page: number, perPage: number) =>
    unwrap(await http.GET(BASE, at(projectId, { filter, page, per_page: perPage }))) as Report,
  apps: async (projectId: string) => unwrap(await http.GET(`${BASE}/apps`, at(projectId))) as { items: AppSecurity[] },
  trend: async (projectId: string, weeks = 5) => unwrap(await http.GET(`${BASE}/trend`, at(projectId, { weeks }))) as { weeks: TrendWeek[] },
  scan: async (projectId: string) => unwrap(await http.POST(`${BASE}/scan`, at(projectId))) as { jobs: string[] },
  accept: async (projectId: string, body: RiskInput) => unwrap(await http.POST(`${BASE}/risks`, { ...at(projectId), body })),
};
