import { client, type Schemas, unwrap } from "@/lib/api";

export type MovedApp = { id: string; registry_id: string; name: string; from_project: { id: string; name: string; slug: string }; to_project: { id: string; name: string; slug: string }; moved: boolean };
export type MoveOut = { dry_run: boolean; project: { id: string; name: string; slug: string }; apps: MovedApp[] };
export type ArchivedFilter = "exclude" | "include" | "only";
export type RemovalOut = { id: string; registry_id: string; name: string; lost: string[]; warnings: string[] };

const post = (path: string, body: unknown) => (client as unknown as { POST: (p: string, o: unknown) => Promise<{ data?: unknown; error?: unknown; response: Response }> }).POST(path, { body });
const get = (path: string, params: Record<string, string>) => (client as unknown as { GET: (p: string, o: unknown) => Promise<{ data?: unknown; error?: unknown; response: Response }> }).GET(path, { params: { path: params } });


export const projects = {
  moveApp: async (app: string, project: string) => unwrap(await post("/api/v1/apps/{app}/move".replace("{app}", encodeURIComponent(app)), { project, dry_run: false })) as MoveOut,
  moveApps: async (apps: string[], project: string) => unwrap(await post("/api/v1/apps/move", { apps, project, dry_run: false })) as MoveOut,
  appRemoval: async (projectId: string, appId: string) => unwrap(await get("/api/v1/projects/{project_id}/apps/{app_id}/removal", { project_id: projectId, app_id: appId })) as RemovalOut,
  projects: async (organizationId: string | null = null, archived: ArchivedFilter = "exclude") => unwrap(await client.GET("/api/v1/projects", { params: { query: { archived } }, headers: organizationId ? { "X-Organization": organizationId } : {} })) as Schemas["ProjectRow"][],
  archiveProject: async (projectId: string, archived: boolean) => unwrap(await client.PUT("/api/v1/projects/{project_id}/archived", { params: { path: { project_id: projectId } }, body: { archived } })),
  archiveApp: async (projectId: string, appId: string, archived: boolean) => unwrap(await client.PUT("/api/v1/projects/{project_id}/apps/{app_id}/archived", { params: { path: { project_id: projectId, app_id: appId } }, body: { archived } })),
  project: async (projectId: string) => unwrap(await client.GET("/api/v1/projects/{project_id}", { params: { path: { project_id: projectId } } })),
  createProject: async (name: string, description = "", teamId: string | null = null) => unwrap(await client.POST("/api/v1/projects", { body: { name, description, team_id: teamId } })),
  deleteProject: async (id: string, repositories = false, cloud = false) =>
    unwrap(await client.DELETE("/api/v1/projects/{project_id}", { params: { path: { project_id: id }, query: { repositories, cloud } } })),
  assignProjectTeam: async (projectId: string, teamId: string | null) => unwrap(await client.PUT("/api/v1/projects/{project_id}/team", { params: { path: { project_id: projectId } }, body: { team_id: teamId } })),
  addApp: async (projectId: string, url: string, install: { type: string; language?: string | null; ci?: string | null } | null) =>
    unwrap(await client.POST("/api/v1/projects/{project_id}/apps", { params: { path: { project_id: projectId } }, body: { url, install } })),
  initApp: async (projectId: string, body: Schemas["InitAppInProject"]) =>
    unwrap(await client.POST("/api/v1/projects/{project_id}/apps/init", { params: { path: { project_id: projectId } }, body })),
  deleteApp: async (projectId: string, appId: string, repository = false, cloud = false) =>
    unwrap(await client.DELETE("/api/v1/projects/{project_id}/apps/{app_id}", { params: { path: { project_id: projectId, app_id: appId }, query: { repository, cloud } } })),
  setAppHost: async (projectId: string, appId: string, sourceHostId: string | null) =>
    unwrap(await client.PUT("/api/v1/projects/{project_id}/apps/{app_id}/host", { params: { path: { project_id: projectId, app_id: appId } }, body: { source_host_id: sourceHostId } })),
  appContextPrompt: async (projectId: string, appId: string) =>
    unwrap(await client.GET("/api/v1/projects/{project_id}/apps/{app_id}/context-prompt", { params: { path: { project_id: projectId, app_id: appId } }, headers: { Accept: "application/json" } })) as Schemas["BriefView"],
  releasesPage: async (projectId: string, appId: string, page: number, per: number) =>
    unwrap(await client.GET("/api/v1/projects/{project_id}/apps/{app_id}/releases", { params: { path: { project_id: projectId, app_id: appId }, query: { page, per } } })),
  pullRequestsPage: async (projectId: string, appId: string, page: number, per: number, head: string | null = null) =>
    unwrap(await client.GET("/api/v1/projects/{project_id}/apps/{app_id}/pull-requests", { params: { path: { project_id: projectId, app_id: appId }, query: { page, per, head: head ?? undefined } } })),
  ci: async (projectId: string, appId: string, page = 1, per = 10, only?: { refs: string[]; shas: string[] }) =>
    unwrap(await client.GET("/api/v1/projects/{project_id}/apps/{app_id}/ci", { params: { path: { project_id: projectId, app_id: appId }, query: { page, per, ...(only ? { ref: only.refs, sha: only.shas } : {}) } } })),
  startCi: async (projectId: string, appId: string, ref: string) =>
    unwrap(await client.POST("/api/v1/projects/{project_id}/apps/{app_id}/ci/run", { params: { path: { project_id: projectId, app_id: appId } }, body: { ref } })),
  syncCi: async (projectId: string, appId: string, page = 1, per = 10) =>
    unwrap(await client.POST("/api/v1/projects/{project_id}/apps/{app_id}/ci/sync", { params: { path: { project_id: projectId, app_id: appId }, query: { page, per } } })),
  pipelines: async (projectId: string, appId: string, job: string | null, status: string | null, page = 1, per = 10) =>
    unwrap(await client.GET("/api/v1/projects/{project_id}/apps/{app_id}/ci/runs", { params: { path: { project_id: projectId, app_id: appId }, query: { job: job ?? undefined, status: status ?? undefined, page, per } } })),
  deployRuns: async (projectId: string, appId: string, q: { stage: string | null; version: string; since: string | null; until: string | null; urls: string[] }) =>
    unwrap(await client.GET("/api/v1/projects/{project_id}/apps/{app_id}/ci/deploy-runs", { params: { path: { project_id: projectId, app_id: appId }, query: { stage: q.stage ?? undefined, version: q.version, since: q.since ?? undefined, until: q.until ?? undefined, url: q.urls } } })),
  pipelineRun: async (projectId: string, appId: string, job: string, number: number) =>
    unwrap(await client.GET("/api/v1/projects/{project_id}/apps/{app_id}/ci/runs/{number}", { params: { path: { project_id: projectId, app_id: appId, number }, query: { job } } })),
  pipelineLog: async (projectId: string, appId: string, job: string, number: number, read: { start?: number; tail?: boolean; before?: number }, node: string | null) =>
    unwrap(await client.GET("/api/v1/projects/{project_id}/apps/{app_id}/ci/runs/{number}/log", { params: { path: { project_id: projectId, app_id: appId, number }, query: { job, start: read.start, tail: read.tail, before: read.before, node: node ?? undefined } } })),
  pipelinePrompt: async (projectId: string, appId: string, job: string, number: number) =>
    unwrap(await client.GET("/api/v1/projects/{project_id}/apps/{app_id}/ci/runs/{number}/prompt", { params: { path: { project_id: projectId, app_id: appId, number }, query: { job } }, headers: { Accept: "application/json" } })) as Schemas["CiFixPromptView"],
  pipelineTests: async (projectId: string, appId: string, job: string, number: number) =>
    unwrap(await client.GET("/api/v1/projects/{project_id}/apps/{app_id}/ci/runs/{number}/tests", { params: { path: { project_id: projectId, app_id: appId, number }, query: { job } } })),
  pipelineArtifacts: async (projectId: string, appId: string, job: string, number: number) =>
    unwrap(await client.GET("/api/v1/projects/{project_id}/apps/{app_id}/ci/runs/{number}/artifacts", { params: { path: { project_id: projectId, app_id: appId, number }, query: { job } } })),
  syncImports: async (projectId: string, appId: string) =>
    unwrap(await client.POST("/api/v1/projects/{project_id}/apps/{app_id}/imports", { params: { path: { project_id: projectId, app_id: appId } } })),
  linkCi: async (projectId: string, appId: string, ciHostId: string | null, job: string) =>
    unwrap(await client.PUT("/api/v1/projects/{project_id}/apps/{app_id}/ci", { params: { path: { project_id: projectId, app_id: appId } }, body: { ci_host_id: ciHostId, job } })),
  backMerge: async (projectId: string, appId: string) =>
    unwrap(await client.GET("/api/v1/projects/{project_id}/apps/{app_id}/back-merge", { params: { path: { project_id: projectId, app_id: appId } } })).back_merge ?? null,
  syncDevelop: async (projectId: string, appId: string, dryRun: boolean) =>
    unwrap(await client.POST("/api/v1/projects/{project_id}/apps/{app_id}/sync-develop", { params: { path: { project_id: projectId, app_id: appId } }, body: { dry_run: dryRun } })) as Schemas["SyncDevelopPreview"],
  protection: async (projectId: string, appId: string, refresh = false) =>
    unwrap(await client.GET("/api/v1/projects/{project_id}/apps/{app_id}/protection", { params: { path: { project_id: projectId, app_id: appId }, query: { refresh } } })),
  setProtection: async (projectId: string, appId: string, enforce: boolean | null) =>
    unwrap(await client.PUT("/api/v1/projects/{project_id}/apps/{app_id}/protection", { params: { path: { project_id: projectId, app_id: appId } }, body: { enforce } })),
  applyProtection: async (projectId: string, appId: string) =>
    unwrap(await client.POST("/api/v1/projects/{project_id}/apps/{app_id}/protection/apply", { params: { path: { project_id: projectId, app_id: appId } } })),
  deployments: async (projectId: string, appId: string) =>
    unwrap(await client.GET("/api/v1/projects/{project_id}/apps/{app_id}/deployments", { params: { path: { project_id: projectId, app_id: appId } } })),
  syncDeployments: async (projectId: string, appId: string) =>
    unwrap(await client.POST("/api/v1/projects/{project_id}/apps/{app_id}/deployments/sync", { params: { path: { project_id: projectId, app_id: appId } } })),
  rollbackPrompt: async (projectId: string, appId: string, target: string, stage: string | null) =>
    unwrap(await client.GET("/api/v1/projects/{project_id}/apps/{app_id}/deploy-targets/{name}/rollback-prompt", { params: { path: { project_id: projectId, app_id: appId, name: target }, query: { stage } }, headers: { Accept: "application/json" } })) as Schemas["RollbackPromptView"],
  recordDeployment: async (projectId: string, appId: string, body: Schemas["RecordDeploymentRequest"]) =>
    unwrap(await client.POST("/api/v1/projects/{project_id}/apps/{app_id}/deployments", { params: { path: { project_id: projectId, app_id: appId } }, body })),
  scopes: async (projectId: string, appId: string) =>
    unwrap(await client.GET("/api/v1/projects/{project_id}/apps/{app_id}/scopes", { params: { path: { project_id: projectId, app_id: appId } } })),
  scopeHealth: async (projectId: string, appId: string) =>
    unwrap(await client.GET("/api/v1/projects/{project_id}/apps/{app_id}/scopes/health", { params: { path: { project_id: projectId, app_id: appId } } })),
  setScopeHealthCheck: async (projectId: string, appId: string, name: string, url: string | null) =>
    unwrap(await client.PUT("/api/v1/projects/{project_id}/apps/{app_id}/scopes/{name}/health-check", { params: { path: { project_id: projectId, app_id: appId, name } }, body: { url } })),
  createScope: async (projectId: string, appId: string, body: Schemas["ScopeRequest"]) =>
    unwrap(await client.POST("/api/v1/projects/{project_id}/apps/{app_id}/scopes", { params: { path: { project_id: projectId, app_id: appId } }, body })),
  updateScope: async (projectId: string, appId: string, name: string, body: Schemas["ScopeRequest"]) =>
    unwrap(await client.PUT("/api/v1/projects/{project_id}/apps/{app_id}/scopes/{name}", { params: { path: { project_id: projectId, app_id: appId, name } }, body })),
  deleteScope: async (projectId: string, appId: string, name: string) =>
    unwrap(await client.DELETE("/api/v1/projects/{project_id}/apps/{app_id}/scopes/{name}", { params: { path: { project_id: projectId, app_id: appId, name } } })),
  deployTargets: async (projectId: string, appId: string) =>
    unwrap(await client.GET("/api/v1/projects/{project_id}/apps/{app_id}/deploy-targets", { params: { path: { project_id: projectId, app_id: appId } } })),
  addDeployTarget: async (projectId: string, appId: string, body: Schemas["DeployTargetRequest"]) =>
    unwrap(await client.POST("/api/v1/projects/{project_id}/apps/{app_id}/deploy-targets", { params: { path: { project_id: projectId, app_id: appId } }, body })),
  updateDeployTarget: async (projectId: string, appId: string, name: string, body: Schemas["DeployTargetRequest"]) =>
    unwrap(await client.PUT("/api/v1/projects/{project_id}/apps/{app_id}/deploy-targets/{name}", { params: { path: { project_id: projectId, app_id: appId, name } }, body })),
  removeDeployTarget: async (projectId: string, appId: string, name: string) =>
    unwrap(await client.DELETE("/api/v1/projects/{project_id}/apps/{app_id}/deploy-targets/{name}", { params: { path: { project_id: projectId, app_id: appId, name } } })),
  migrateName: async (projectId: string, appId: string, target: string, scope: string, dryRun: boolean) =>
    unwrap(await client.POST("/api/v1/projects/{project_id}/apps/{app_id}/deploy-targets/{name}/migrate-name", { params: { path: { project_id: projectId, app_id: appId, name: target } }, body: { scope, dry_run: dryRun } })) as Schemas["NameMoveView"],
  applyTargetOverlay: async (projectId: string, appId: string, name: string) =>
    unwrap(await client.PUT("/api/v1/projects/{project_id}/apps/{app_id}/deploy-targets/{name}/overlay", { params: { path: { project_id: projectId, app_id: appId, name } } })),
  readiness: async (projectId: string, appId: string, tag: string) =>
    unwrap(await client.GET("/api/v1/projects/{project_id}/apps/{app_id}/releases/{tag}/readiness", { params: { path: { project_id: projectId, app_id: appId, tag } } })),
  readinessPrompt: async (projectId: string, appId: string, tag: string, stage: string) =>
    unwrap(await client.GET("/api/v1/projects/{project_id}/apps/{app_id}/releases/{tag}/readiness/prompt", { params: { path: { project_id: projectId, app_id: appId, tag }, query: { stage } }, headers: { Accept: "application/json" } })) as Schemas["ReadinessPromptView"],
  checkReadiness: async (projectId: string, appId: string, tag: string, stage: string | null = null) =>
    unwrap(await client.POST("/api/v1/projects/{project_id}/apps/{app_id}/releases/{tag}/readiness", { params: { path: { project_id: projectId, app_id: appId, tag } }, body: { stage } })),
  releaseNotes: async (projectId: string, appId: string, tag: string, resultId: string, dryRun: boolean) =>
    unwrap(await client.POST("/api/v1/projects/{project_id}/apps/{app_id}/releases/{tag}/notes", { params: { path: { project_id: projectId, app_id: appId, tag } }, body: { result_id: resultId, dry_run: dryRun } })),
  appActivity: async (projectId: string, appId: string, kind: string | null = null, limit = 10) =>
    unwrap(await client.GET("/api/v1/projects/{project_id}/apps/{app_id}/activity", { params: { path: { project_id: projectId, app_id: appId }, query: { kind, limit } } })),
  timeline: async (projectId: string, appId: string, tag: string) =>
    unwrap(await client.GET("/api/v1/projects/{project_id}/apps/{app_id}/releases/{tag}/timeline", { params: { path: { project_id: projectId, app_id: appId, tag } } })),
  adoption: async (projectId: string) =>
    unwrap(await client.GET("/api/v1/projects/{project_id}/adoption", { params: { path: { project_id: projectId } } })),
  installApps: async (projectId: string, body: Omit<Schemas["ProjectInstallRequest"], "type"> & { type?: string }) =>
    unwrap(await client.POST("/api/v1/projects/{project_id}/install", { params: { path: { project_id: projectId } }, body: body as Schemas["ProjectInstallRequest"] })),
  adoptionPrompt: async (projectId: string, appId: string, job: string) =>
    unwrap(await client.GET("/api/v1/projects/{project_id}/adoption/{app_id}/prompt", { params: { path: { project_id: projectId, app_id: appId }, query: { job } }, headers: { Accept: "application/json" } })) as Schemas["BriefView"],
  importOrganizations: async (host: string) => unwrap(await client.GET("/api/v1/import/{host_id}/organizations", { params: { path: { host_id: host } } })),
  importPreview: async (host: string, login: string) =>
    unwrap(await client.GET("/api/v1/import/{host_id}/organizations/{login}", { params: { path: { host_id: host, login } } })),
  importOrganization: async (body: Schemas["ImportRequest"]) => unwrap(await client.POST("/api/v1/import", { body })),
};
