# Architecture

```mermaid
flowchart TB
    browser[Browser]
    agent[Claude Code · Codex · Cursor]
    term[Terminal]

    subgraph web["apps/web — Next.js"]
        ui[Pages + server actions]
        auth[sessions · cookies via /api/auth]
        v1["/api/v1/* → rewrite to the API"]
    end

    subgraph api["action-platform-api serve — FastAPI"]
        reg[apps registry]
        ws[(disposable clones under the temp dir)]
        db[(database)]
    end

    core[[action_platform.core]]
    hosts{{GitHub · GitLab · Bitbucket · generic}}

    browser --> ui
    ui --> auth
    ui -->|"JSON over /api/v1"| api
    agent -->|"mcp --remote · Bearer token"| v1
    v1 --> api
    term -->|"action-platform …"| core
    api --> core
    api --> ws
    api --> db
    core -->|"push · release · pull request"| hosts
```

## Packages

```
action_platform/
  core/
    manifest/     Manifest: platform.toml as an object (project, source_host, services; rename, set_owner, set_description, set_source_host, set_deploy_target, set_service)
    scaffold/     sources (TemplateSource, LocalTemplateStore: checkouts), catalog (Matrix, Leaf, Cloud, Service, load_matrix), language (LanguageDetector), renderer (TemplateRenderer: cookiecutter and plain overlays, which templates are trusted with hooks, the symlink check), sandbox (the process a template renders in: no credentials in its environment, sandboxed Jinja), scaffolder (Scaffolder: generate, apply_cloud, apply_service, push), publisher (Publisher: git init, first commit, remote, push), installer (Installer: plan/apply)
    flow/         repository (Repository: every git command on one clone, composed from repo/ — runner (injectable GitRunner), branches, history, tags, remotes, sync: follow_remote, stashed), local/ and hosted/ (git-flow on a working copy and asked of a remote without a clone), workflow (GitFlow: audit, start, propose, open_pr, install_hooks), hooks (the hook shims and what pre-commit, commit-msg and pre-push check), gitflow (the rules as pure functions), git (ref/url policy, per-request credentials), protection (git-flow enforced on the code host), stages (where an app stands in the flow), sync (whether develop holds what the stable branch has), waiting (how a check that is not green is told)
    release/      versioning (Version, VersionFiles), changelog, components, release (Releaser: plan → apply), hosted (a release cut through the code host's API, without a clone), landing (how a release reaches a protected branch), promotions, notes (release notes), deploy (Deployer), readiness (Readiness: can a release reach a scope)
    service_access/  access on the services a team uses: AccessProvider and Directory (the contracts), the mapping and the diff (policy), Access (who, audit, sync, grant, revoke, offboard), Http (the JSON client plugins share)
    ai/           AITask (what a feature reads, its versioned prompt under prompts/<task>/, its schema and the deterministic check of the answer), AIRunner (collect → mask → budget → generate → check → one retry with what the check refused), SecretMasker (the one masking the briefs and every AI path use), ground (every item cites the inputs it came from), AIAgent (a tool-calling loop over `AIProvider.step` with a budget of turns, tokens and time, a stop check and a transcript), tools/ (the fix toolset bound to a Sandbox: list, read, search, write and patch files inside the checkout, the app's `ap-build` verbs, relock, git diff, finish), prompts/fix (the agent's system prompt)
    scopes.py     ScopeSpec (name, kind, criticality), release shapes, the acceptance policy, [[scopes]]
    config.py     Config.from_toml → source host (tokens from the machine unless given), deploy targets, components
    files.py      the fixed file names: platform.toml, LAST_VERSION, CHANGELOG.md, the hooks directory
    context.py    Context, DeployResult, Diagnosis, PRRef, ReleaseRef
    facade.py     ActionPlatform: the facade the CLI, MCP and API call (releaser, deployer, readiness, flow)
    process.py    stream(args): a subprocess whose lines go to the log sink as they arrive
    rollout/      deployment strategies: the plans the core owns and the operations a deploy target offers to run them
    hub/          the hub: skills, plugins and assets published, scored and installed
    secrets/      the secrets backend interface and how the core finds the installed ones
    feedback/     feedback about the platform itself: redaction, fingerprint and report
    vulnerabilities/  known vulnerabilities in a repository's dependencies
    security/     where the platform may connect and what it may echo: outbound destinations, redaction
    operations.py the public operations (`<resource> <verb>` in the CLI, `<resource>_<verb>` in MCP), declared once
    access.py     roles, permissions and token scopes
    targets.py, target_edit.py   deploy targets as platform.toml declares them, and edits to `[deploy]`
    wiring.py, extensions.py, module.py   the slots a plugin replaces and the discovery of extensions
    remote_view.py, repo_view.py   the files of a repository at one ref without a clone
    moved.py      the old import paths that re-export what moved, with a warning
  runtime/        the process around the core: options (configuration slices, one frozen dataclass per concern, each parsed by `from_env(mapping)`), settings (`settings`: those slices read from the process environment when asked for), env (dotenv loading, called by the entry points — importing the library reads nothing), observability (Sentry init shared by the CLI and the API), logging (the `action_platform` logger and the log sink: `capture(sink)` routes records and `emit(line)` to whoever follows the job), console, dispatch
  providers/
    source/       rest (urllib helper), github, gitlab, bitbucket, generic; build_source_host(kind, …)
    ai/           AI providers: GrokProvider (xAI, `xai-sdk`, the `ai` extra; `generate` for structured answers, `step` for one tool-calling turn), FakeProvider for tests (scripted answers and steps); build_ai_provider(kind, …), others from the `action_platform.ai_provider` entry-point group
    protection/   git-flow on the code host: github (rulesets: protected branches, release/** reserved for the GitHub App, names), gitlab (protected branches, push rules), bitbucket (branch restrictions); build_branch_protection(kind, …)
    ci/           CI that lives in a code host
    deploy/       deploy kinds that verify at the destination
    access/       access on the code host
    secrets/      the secrets backends the library ships
  abc/            the contracts: Plugin and Option (plugin.py), SourceHost, CIRunner, DeployTarget and TargetOperations, ObserveDriver, BranchProtection, ReleaseStrategy, ChangelogRenderer, WorkingCopy, TemplateStore, AIProvider (generate, step), Sandbox (a checkout and the commands run in it)
  remote/         client (urllib): device-flow login, scoped token exchange, every /api/v1 call; credentials file
  mcp/            server (local, `--remote` or several `--profile`s), tools/ for the local and the remote server, catalog, prompts, next_steps, annotations, schemas, map (the generated docs/reference_mcp_map.md)
  cli/            Typer: commands/ (one module per command group), setup.py assembles the app, alias.py the deprecated names, session_hooks.py the agent session hooks, observe.py, apply.py
  plugins/        discovery, on/off state, options; ci: the runner of a CI server a plugin brings and the plain answers of the `pipelines_*` tools and `action-platform pipelines`
  bootstrap.py    `bootstrap(component)`: the start of every entry point (CLI, MCP server, API serve/worker/db and the uvicorn factory) — `.env`, then Sentry; `project(root)`: the facade for a project on disk
apps/web/         the web app: `app/` holds the routes (pages of a few lines), `features/<context>/` the code — projects (list, apps, app view, the wizard), activity, releases, deployments, configuration, templates, organization, integrations (Git, shown on Connect → Git), access (Team → Access), plugins, account — each with `index.ts` (what pages import), `actions.ts` (server actions) and its tests; `lib/` (the generated OpenAPI client in `lib/api.ts`, its calls grouped per context under `lib/api/{organization,projects,integrations,jobs,access}.ts` and re-assembled as `v1`) and `components/` are shared. ESLint `no-restricted-imports` keeps pages on a feature's index and features off other features' internals.
deploy/           Dockerfiles, compose, install.sh
apps/api/app/  (package `app`, depends on the library, never the other way round)
  api/            FastAPI: app (factory, AP_API_TOKEN middleware for the routes outside /api/v1 and /api/auth, Sentry), gate (the /api/v1 ASGI gate: body, scope rewrite, threadpool — the decisions live in `services/access/planner`), dependencies (typed: CallerDep, OrgDep, ReleasesDep… so a route declares what it needs), ratelimit, routes — every router, one file per context mirroring the menu: activity, apps, releases, deployments, configuration, templates, jobs, identity; auth/ (sessions, setup, invitations, device), organization/ (members, invitations, identity, settings, sessions = connected apps, audit = the audit events), integrations/ (hosts, oauth_apps, oauth_flow, github_app, template_sources, plugins), projects/ (projects, apps, organization_import)
  core/           abc (HostProvider, HostDirectory: one implementation per code host — releases and pull requests come from the library's SourceHost), access (the permission rules per route), auth (crypto, jwt, passwords, secrets, cookies — the service is `services/auth`), db (models — one module per context: auth, organization, projects, configuration, activity, integrations, jobs —, database, migrations), shared (clock, ids, urls, http, credentials)
  repositories/   data access by context, each exposing one composed class on a session: workspace (registry rows, drafts, source), configuration (ConfigStore), organization (OrganizationRepository: organizations, members, teams, invitations; AuditEvents: the audit events), projects (ProjectsRepository: projects, apps; AdoptionStore: where each app stands), integrations (code hosts, CI hosts, OAuth apps, template sources), releases (ReleaseStore: one row per tag); `base.DirectoryBase` is the session they share
  services/       access (Caller, Authorizer: role ∩ scope ∩ reach, JobDispatcher: async and import jobs, Planner: one /api/v1 call decided, request enrichment, AccessDirectory: the one session composition the gate and the jobs read), projects (service; apps: inventory, scaffolding, remote; organization_import: gateway, preview, the import steps and ImportDirectory — the one place that spans organization, projects and integrations; adoption: the state of each app and the `install` job that opens install pull requests for many apps), auth (AuthService: accounts, sessions, first organization, device flow, API tokens), organization (sessions: TokenMinter; directory: OrganizationDirectory, the people and the audit events their changes leave; audit: AuditTrail), workspace (disposable clones, manifest, state, app_context: an app's repository, configuration and tags for the other contexts, git_auth: credentials applied to a config and to git for one call), activity (git-flow on the clone; imports: releases, pull requests and the clone's tags through the library's providers), ci (runner of an app, imported runs; pipelines: every job of an app read live — runs, stages, logs, tests, artifacts — and the organization's queue and executors, with known secret shapes masked), releases, deployments (service, env, identity, records: every delivery of a release to a target), configuration (service, commit), integrations (hosts: one HostProvider per code host, OAuth state, access report, HostConnector, FreshCredentials: the token refresh, IntegrationsDirectory: the repositories plus the refresh on one session; plugins: the bundled ones and their per-organization options), templates (sources: which repository and the matrix view; service; published index), jobs (queue, context, registry — kind → handler, filled by the contexts —, handlers, worker), deploy (the environment a deploy job carries), identity (issuer, signer)
  schemas/        the Pydantic models behind the OpenAPI contract, one module per context (common, auth, organization, integrations, projects, organization_import, apps, activity, releases, deployments, configuration, templates, identity, jobs); routes import from the owning module
  cli/            `action-platform-api serve | worker | db` — the process entry points, the only place that composes services
  modules/        the contexts moved out of the layers, one package per module, each with its own api/, services/, repositories/, models/, schemas/ and, when it runs jobs, kinds.py and jobs.py: governance (approvals, approval policies, freezes), context (the Markdown notes kept on an app or a project) — see [Modules](#modules)
  shared/         what every module builds on and that holds no business rule: db (the declarative base, column types, session)

```

The library has the same shape: `core` reaches plugins only through `core/extensions.py` (a `Protocol` — hooks after release, deploy and pull request; disabled packages; overlay roots) that `action_platform/__init__.py`, the composition root, wires to the plugin registry. Rule of the layers: `api/routes → services → repositories → schemas → core` — enforced by `.importlinter` (`lint-imports` in the code-quality workflow), which also keeps `fastapi` out of services and repositories, `schemas` and `core` free of services, the app contexts `releases`, `deployments` and `templates` independent of one another (a context reaches another only through its package `__init__`; `configuration` uses `templates` that way), `projects` off `ci` and `deployments`, the library out of `app`, and `core` off `plugins`/`mcp`/`cli`/`remote`. A service never imports FastAPI: it refuses with a domain error from `core/errors.py` (`Invalid`, `Forbidden`, `NotFound`, `Conflict`, `Gone`, `NeedsInstall`, `Upstream` — every one an `ActionPlatformError` with a `status`), and one exception handler in `api/app.py` (and the gate) turns it into the HTTP answer. The worker runs the same services and sees plain exceptions.

### Objects in the core

Every operation starts from a `Repository` — one clone, every git command as a method, credentials and identity taken from the request context — and layers on top of it:

| Object | Does | Where used |
|---|---|---|
| `Manifest.of(root)` | reads and edits `platform.toml` table by table | install, generate, API configuration |
| `GitFlow(repo)` | `audit()`, `start(kind, code)`, `propose()`, `open_pr()`, `install_hooks()` | CLI `branch`/`pr`/`gitflow`, MCP, API flow |
| `Releaser(config, repo)` | `plan(level)` → `ReleasePlan` (dry run), `apply(plan)`; a refused push undoes commit and tag | CLI/MCP/API release |
| `Deployer(config, repo)` | deploy, rollback, diagnose, destroy through the `[deploy]` targets | CLI/MCP/API deploy |
| `Readiness(config, root, deployer)` | `check(stage, version)` → `list[Check]`: static checks at the release tag plus each target's `readiness(ctx)`; builds nothing | CLI `readiness`, API `readiness` job |
| `Installer(root, …)` | `plan()` / `apply()`: platform.toml, LAST_VERSION, AGENTS.md, quality config, CI files, hooks | CLI `install`, API import |
| `TemplateStore()` | `official()` and `checkout(source)` clones of template repositories | matrix loading |
| `Version` / `VersionFiles` | semver value object; the files a project declares its version in | releaser |

Rules that need no repository — branch names, commit messages, merge targets — are the `Rules` object in `flow/gitflow.py`, mirrored by `gitflow.sh` in the [ci-scripts](https://github.com/actionplatform/ci-scripts) repository for CI. `ActionPlatform` is the facade the CLI, MCP and API call; it exposes `releaser`, `deployer`, `readiness` and `flow` for one project.

Every process is a class in a slot of `core/wiring.py` (`gitflow_rules`, `gitflow`, `releaser`, `deployer`, `readiness`, `installer`, `scaffolder`); callers write `wired.releaser(config, repo)` and a plugin may put a subclass in the slot. `wired` is the process's `Wiring` (`Wiring.default()`), where installed plugins replace slots; `ActionPlatform(config, wiring=...)` takes another, and every process the facade starts resolves through it — a test builds its own `Wiring()` instead of replacing slots in the shared one. Named providers — deploy targets, CI runners, source hosts, release strategies, changelog renderers — come from entry-point groups (`core/module.py`) and platform.toml picks one by name; the core's own (`semver`, `conventional`) live in `core/release/policies.py`. `plugins/` discovers the `action_platform.plugins` group, keeps the on/off state, registers tools and commands and calls the lifecycle hooks — see [plugins](use_plugins.md) and [writing a plugin](contribute_plugins.md).

## Contexts

The API and the web app are one deployable each, cut into the same contexts — the menu of the web app is the list. Every layer of the API has a subfolder per context, so a feature is found by its name in every layer, and the layers keep their one concern:

| Context | Owns | `api/routes` | `services` | `repositories` | `schemas` | `core/db/models` | `apps/web/features` |
|---|---|---|---|---|---|---|---|
| Activity | branches, pull requests, imported releases and PRs | `activity.py` | `activity/` (+ `imports/`) | — | `activity.py` | `activity.py` | `activity/` |
| Releases | versions, notes, tags | `releases.py` | `releases/` | — | `releases.py` | — | `releases/` |
| Deployments | deploy, rollback, diagnose, per-app identity and env | `deployments.py` | `deployments/` | — | `deployments.py` | — | `deployments/` |
| Configuration | `platform.toml` in the database, the file as mirror | `configuration.py` | `configuration/` | `configuration/` | `configuration.py` | `configuration.py` | `configuration/` |
| Projects | projects, apps, scaffolding, import of an organization | `projects/`, `apps.py` | `projects/` (+ `apps/`, `organization_import/`) | `projects/` | `projects.py`, `apps.py`, `organization_import.py` | `projects.py` | `projects/` |
| Templates | template sources, the matrix, the published index | `templates.py` | `templates/` | — | `templates.py` | — | `templates/` |
| Organization | members, teams, invitations, settings, connected apps, audit events | `organization/` | `organization/` | `organization/` | `organization.py` | `organization.py` | `organization/` |
| Integrations | GitHub, GitLab, Bitbucket (OAuth apps, tokens), template sources, the plugins and their options | `integrations/` | `integrations/` (+ `hosts/`, `plugins/`) | `integrations/` | `integrations.py` | `integrations.py` | `integrations/` (Git, on Settings), `plugins/` |
| Auth | accounts, sessions, device flow, API tokens | `auth/` | `auth/` | — | `auth.py` | `auth.py` | `account/` |
| Service access | access on the services the bundled plugins own, mapped from members, roles and teams | `service_access.py` | `service_access/` | — (organization repository, plugin options) | `service_access.py` | — | — |
| Identity | the platform as OIDC issuer: JWKS and the short-lived tokens the clouds trust | `identity.py` | `identity/` | — | `identity.py` | — | — |
| Protection | git-flow enforced on the code host: the policy, each rule's state, drift events, the organization's default | `protection.py` | `protection/` | `protection/` | `protection.py` | `protection.py` | `protection/` |
| Freezes (module `governance`) | freeze windows, the `scope.freeze` check of a deploy, the calendar of production deploys, the organization's time zone they are read in | `modules/governance/api/freezes.py` | `modules/governance/services/freezes/` | `modules/governance/repositories/freezes/` | `modules/governance/schemas/freezes.py` | `modules/governance/models/freezes.py` | `freezes/` (Calendar, the time zone card) |
| Approvals (module `governance`) | approval policies per action (organization and per-project override), who they resolve to, approval requests, their decisions, events and e-mails, the sweep | `modules/governance/api/approvals.py` | `modules/governance/services/approvals/` | `modules/governance/repositories/approvals/` | `modules/governance/schemas/approvals.py` | `modules/governance/models/approvals.py` | `approvals/` (Approvals list and request page, the waiting banner of a deploy), `approval-policies/` (Policies) |
| Context (module `context`) | Markdown notes kept on a project or an app, their search, the *Team context* section of the context prompts | `modules/context/api/entries.py` | `modules/context/services/` | `modules/context/repositories/` | `modules/context/schemas/` | `modules/context/models/entries.py` | — |
| Jobs | the queue, the worker, kind → handler | `jobs.py` | `jobs/` | — | `jobs.py` | `jobs.py` | — |

Two folders are not contexts but the glue between them: `services/access` (who calls, what it targets, whether the call becomes a job — the gate's decisions) and `services/workspace` (the disposable clone every app context works on). A context reaches another only through that context's package `__init__` — `AccessDirectory`, `ImportDirectory` and `IntegrationsDirectory` are the compositions that span repositories of several contexts on one session, and they live in the context that needs them.

**Rule: new code goes in the context folder of each layer.** A route in `api/routes/<context>`, its service in `services/<context>`, its data access in `repositories/<context>`, its models in `schemas/<context>.py` and `core/db/models/<context>.py`, its screen in `apps/web/features/<context>`. A new context is a new folder in every layer it touches, added to `routers` in `api/routes/__init__.py` and to the navigation in `apps/web/components/layout/nav.ts`; `.importlinter` and ESLint keep the layers and the contexts apart.

## Modules

The API is moving from layers-first to modules-first, one context at a time, so a module can later run as its own service ([#1559](https://github.com/actionplatform/action-platform/issues/1559)). A module is a package under `app/modules/`:

```
app/modules/<module>/
  __init__.py     the interface: the only thing the rest of the API imports
  api/            routes and the HTTP dependencies; its __init__ is what app.api mounts and declares
  services/  repositories/  schemas/  models/
  kinds.py        the job kinds it owns
  jobs.py         what runs each of them; register_jobs() is called by the worker's handler table
app/shared/       what every module builds on and that holds no business rule
```

Rules, enforced by `.importlinter`:

1. A module imports another only through its package (`from app.modules.governance import FreezesService`), never a file inside it (`modules-independent`). The rest of the API does the same (`modules-internals`); `app.api` alone imports a module's `api` package, and only that package (`modules-http`, `modules-http-internals`); the worker's handler table alone imports its `jobs` (`modules-jobs`).
2. Inside a module, `api | jobs → services → repositories → schemas → models` (`modules-layers`); services raise domain errors and build no SQL, routes reach no repository or model, and below the routes nothing imports `app.api`, below the services nothing imports `app.services` (`modules-below-api`, `modules-data-below-services`) — the same contracts as the layers.
3. `core` and `shared` import no module (`shared-below-modules`).
4. Each table has one owning module, declared in that module's `models/`.
5. Job kinds belong to the module that runs them.
6. Moving a context into a module changes no route prefix, no HTTP contract and no behaviour.

The interface loads each name on first access (`__getattr__` over a table of names, typed through `TYPE_CHECKING` imports), so a context the module imports can import the module back: `deployments` reads approval requests through `RequestStore` while governance's services use `deployments`.

## The API

Every route, the credentials contract and the OpenAPI client are in [api](use_api.md). Two processes share the code and the database: `serve` (FastAPI) answers, `worker` runs what takes time.

### A call through the gate

```mermaid
flowchart LR
    C[browser · CLI · MCP] -->|/api/v1/apps/id/deploy| G[gate]
    G --> PL[Planner: caller, role ∩ scope ∩ reach, target app]
    PL -->|reads, dry runs| R[route → service → core on the clone]
    PL -->|sync, push, release, deploy| D[JobDispatcher → job row]
    D -->|202 job id| C
    W[worker] -->|claim| D
    W --> H[handlers: kind → service]
    H --> R
```

The Planner (`services/access/planner.py`) is the one place the gate reads the database: who calls, which app, whether the call becomes a job. The JobDispatcher refuses a second `deploy` to a stage that already has one live (`409`) and records whether the caller manages the organization — the deploy token then carries `org.manage`, which the cloud side may require to register the app.

### Jobs

| Kind | Queued by | Handler does |
|---|---|---|
| `sync` | `POST apps/{id}/sync` (async) | `git ls-remote`, and when a ref moved the snapshot from the host's API (`ReadsRepository`) with the drafts laid over it. A host without that API, or one that fails, only updates the snapshot's branches and tags from the refs. An app seen for the first time without host access is read once from a temporary clone. Then the host's activity is imported. A host that names the repository (`DescribesRepository`, GitHub today) moves the app's url and `source_host.repo` to its current name after a rename or a transfer; a failure of that question never fails the sync |
| `release` | `POST apps/{id}/release` (async) | `HostReleaser` through the code host ([no clone](#reading-a-repository-without-a-clone)), else `Releaser.plan → apply` on a clone of the branch made for the job; on a protected branch both land the bump through a `release/X.Y.Z` pull request, wait for its checks, merge it with the shared merge service and tag the merge commit, never pushing the branch |
| `deploy` | `POST apps/{id}/deploy` (async) | `Deployer` on the tagged release, read through the code host ([no clone](#reading-a-repository-without-a-clone)), with the app's identity token and the plugin options as env |
| `deploy_step` | a `deploy` with a strategy other than plain `recreate`, then itself; `promote`, `resume`, `abort` on a deployment | the deployment's current step ([strategies](concept_deployments.md#strategies)): a wait reschedules the job for `not_before`, an operation is called on the target (after a `status` check when its worker died), the next step is queued |
| `readiness` | after a `release` cut here, one per stage; `POST projects/{p}/apps/{a}/releases/{tag}/readiness` | `Readiness.check` on the files at the tag, read through the code host (`ReleaseFiles`, [no clone](#reading-a-repository-without-a-clone)), with the app's identity token and env, the verdict and checks stored in `release_readiness`; `POST apps/{id}/deploy` refuses a blocked stage unless `force` |
| `push` | `POST apps/{id}/push` (async, `app.flow`) | the caller's git bundle fetched into a temporary blobless clone, the branch audited by `GitFlow.push` (protected branches and non-Conventional commits refused, never forced) and pushed with the organization's host credentials; with `pull_request`, `GitFlow.open_pr` opens it or updates the open one; the clone is deleted |
| `import` | after a sync or release | releases and pull requests copied into the platform's tables |
| `import_organization` | the organization import wizard (`import_github` is the earlier name, still run) | repositories, teams, people and projects from a GitHub organization, GitLab group or Bitbucket workspace |
| `install` | `POST projects/{id}/install` (Adoption) | per app of the project: the installer's plan on a fresh clone, else a commit on `chore/<code>` and a pull request; the state of each app in `app_adoption` |
| `protection` | `PUT projects/{p}/apps/{a}/protection` turning it on; the sweep, per enforced app | `apply`: the git-flow rules on the code host through `action_platform.providers.protection`; `reconcile`: read the host, apply again on drift, the event in `protection_event` (the app's Activity) |
| `protection_sweep` | the worker on start, then itself every hour | a `protection` job for every app whose `[gitflow.protection]` (or the organization's default) enforces the rules |
| `retention_sweep` | a worker that takes `retention_sweep` (`worker` in the compose files), an hour after start, then itself every day | deletes `done` jobs created more than `AP_JOB_RETENTION_DAYS` (30) days ago with their `job_log` lines, in batches of 500, keeping the ones a deployment, a deployment step, a release check, a change run or a Fix with AI run references; and the `host_response` answers stored before the same moment; and the `platform_event` rows older than `AP_EVENT_RETENTION_DAYS` (30) days |
| `sync_sweep` | a worker that takes `sync_sweep` (any worker without `--kinds` or `--exclude-kinds` leaving it out; `worker-sync` in the compose files), on start, then itself every minute | a `sync` job for every app whose `next_sync_at` came (up to 200 a run); the next turn is 2 min after a change in the last hour, 10 min within a day, 1 h within a week, 6 h after that, 1 h for an app never seen changing; a sync that moved a ref, a release or a push makes the app hot again; a scheduled sync that moved no ref stops after `git ls-remote` and imports nothing; the same run queues a check (an `ai_fix` job) of every Fix with AI run waiting on CI whose next check came, and a `deployments_sync` job for every app with a deployment of a CI-run target still queued or running, started in the last day |
| `deployments_sync` | `sync_sweep`, per app with an observed deployment still queued or running (one live per app) | the app's observed pipelines read again through `sync_observed`, so the deployment gets its run's end; then the unverified successes asked at their destination |
| `security_scan` | `POST projects/{id}/security/scan` (user priority, one per app); the sweep, per app; a deployment that turns successful (`watch_deployments`, after the commit, queued after any scan already running) | the app's lockfiles read from the host's API (`ReadsRepository`, no clone) at the default branch, at the release each scope runs and at the newest release, matched against OSV.dev (`action_platform.core.vulnerabilities`), the `engines` of each npm fixed version read once from the npm registry; findings in `vulnerability_finding` with when each was first seen, last seen and fixed; holds the app's `security` lock |
| `security_fix` | `POST projects/{id}/security/fix-pr` (user priority, one live per app) | the open findings of the default branch with a fixed version, accepted risks left out, bumped in a temporary clone to the highest fix inside each installed major line, a package with copies in several lines overridden under the parents of each copy (`action_platform.core.vulnerabilities.remedy`: manifest edits, the package manager relocks without scripts, npm and pnpm at the version CI installs when the workflows, `packageManager` or the Node line CI runs say which, the lockfile parsed again), committed on `bugfix/<yyyymmdd>-security-<slug>` from the integration branch, pushed with the organization's host credentials and opened as a pull/merge request through the source host provider; the clone is deleted; an open fix pull request of the app is answered instead; holds the app's `security` lock |
| `ai_fix` | `POST projects/{p}/apps/{a}/ai-fix` (user priority, one active run per app and target); a check of a CI-mode run from `sync_sweep` or a CI webhook delivery for the app; an attempt after a red check | CI mode: the model reads and writes files through the host (`HostView`, writes in memory, no command), then an issue, a commit on `bugfix/<issue>-<slug>` through the host API, the hosted git-flow audit and a draft pull request labelled `ai-fix`; the run waits in `waiting_ci` with no job held. A check reads the pull request's CI: green marks it ready for review, red queues an attempt (3 in all), nothing reported in 15 minutes leaves it `unverified`. Sandbox mode: the model and the app's own commands in a sandbox, the pull request only when the app's tests pass there. The run, its steps and transcript in `ai_fix_run` |
| `merge` | `POST apps/{id}/merge` (async; a dry run answers inline) | the shared merge service merges the pull request once CI is green, reviews are in and git-flow passes; a merge into the stable branch queues a `back_merge` |
| `back_merge` | a merge or release that moved the stable branch; a CI event or timer for an open back-merge | the `chore/sync-<main>-<ref>` branch and its pull request into develop; in auto mode the platform merges it once the merge plan passes, a conflict or failed gate leaves it open with the reason |
| `change_run` | a configuration change flow starting; the same run waiting on CI, a release or a deploy | starts the change, or checks the one waiting, and moves it to its next step |
| `ai_task` | `POST projects/{p}/apps/{a}/ai/{task}` | one registered AI task on one app: a proposal stored for review, never a change to the repository |
| `connection_check` | `connection_sweep`, per organization with saved options for a checkable plugin | the plugin's connection check with the saved options, its result kept for the Connect pages |
| `connection_sweep` | the worker on start, then itself every day | a `connection_check` job for every organization that saved options for a checkable plugin |
| `health_sweep` | the worker on start, then itself every 5 minutes | a GET to the health check URL of every scope that declares one (10 seconds, no private address unless the operator allows it); the latest state (healthy, degraded, down), status code, latency and time are kept per scope |
| `approval_notify` | an approval request's event (`approval.requested`, `approval.decided`, `approval.expiring`, `approval.cancelled`, `approval.executed`) | the e-mails of that event through the platform's SMTP: approvers when a request opens or is about to expire, the requester when it ends; nothing without `AP_SMTP_HOST`. |
| `approval_run` | the last approval of a request holding a team membership or app settings change | the change as it was shown, after checking that what it replaces did not change; the outcome on the request |
| `approval_sweep` | the worker on start, then itself every five minutes | expires pending [approval requests](concept_approvals.md) past their time, cancels those whose release, branch or readiness changed (aborting their deployments), and queues the reminder of each one two hours from expiring |
| `live.sweep` | the worker on start, then itself every 15 seconds | each machine announced online whose last call to `POST /live/events` is 90 seconds old is marked offline and a `machine.offline` stream event recorded |
| `live.prune` | the worker on start, then itself every hour | live tasks ended (or started, when they never ended) before the organization's `live_retention_days` (30) with their stages and lines, routine runs as old, `live_event` rows older than ten minutes, machines unseen for 90 days |
| `security_sweep` | the worker on start, then itself every day | a `security_scan` at the lowest priority for every app |
| `destroy` | `DELETE projects/{p}/apps/{a}?cloud=true` | every stage's stack down through the target, then the app off the platform |
| `destroy_project` | `DELETE projects/{id}?cloud=true` | the same for each app, then the project |
| `destroy_scope` | `POST projects/{p}/apps/{a}/scopes/{name}/destroy` | what one scope runs down through its targets (every one serving it, or the one named), checked against freezes again when it runs; the scope stays |
| `destroy_organization` | `DELETE organizations/{id}?cloud=true` | every app's stacks down, then the organization and everything it owned |

While a job runs, the worker captures the library's log records and every line a plugin emits (`action_platform.runtime.logging.capture`) into `job_log`, flushed every half second; `GET jobs/{id}/logs?after=` serves them and the web follows a live run by polling. Every line is masked before it is stored: the secret values the job's organization keeps on the platform (sealed plugin options, its own and the platform's, and the tokens of its code hosts, CI hosts and connected services, eight characters or longer) verbatim, then the secret shapes the CI logs mask (`action_platform.core.security.redact`). Lines are masked again by shape when they are served, so rows stored before masking are not shown raw; they leave the table with their job through the `retention_sweep`.

Kinds are registered in `services/jobs/handlers.py`, and a module's in its `jobs.py`, which the handler table calls (`register(kind, factory, locks=...)`, `locks` naming what a job holds while it runs: `workspace` for the kinds that change the app's clone, `protection`, `security`, `deploy` for one deploy or rollout step per app and scope); the worker builds the table once with `JobServices` and claims with `SELECT … FOR UPDATE SKIP LOCKED`, highest `priority` first (user work, then scheduled work, then the sync sweep and its syncs), oldest first within one, skipping organizations that already have `--org-cap` jobs running. A job is one row: kind, status, payload (the enriched body, the organization, the app, the user, `manages`), attempts, result or error — what the Deployments history shows.

### A deploy, end to end

```mermaid
sequenceDiagram
    autonumber
    participant U as web
    participant A as API (gate)
    participant W as worker
    participant L as core Deployer
    participant T as target (apx-aws)
    participant X as AWS STS
    U->>A: POST apps/{id}/deploy {stage, version, dry_run: false}
    A->>A: role ∩ scope ∩ reach · no live deploy for the stage
    A-->>U: 202 {job}
    W->>W: claim · JobContext (credentials, plugin options as AP_AWS_LAMBDA_ROLE_ARN, AP_APP)
    W->>L: deploy(stage, version) with identity=minter(org, app, stage)
    L->>L: checkout tag v<version> (refused without a tag)
    L->>T: preflight(ctx) · deploy(ctx)
    T->>X: AssumeRoleWithWebIdentity (token from ctx.identity_token, session tag action-platform:prefix)
    T->>T: sam build · sam deploy --stack-name ap-org-project-app-stage
    T-->>L: DeployResult(url)
    L-->>W: results → job done
    U->>A: GET jobs/{id} (polled) → history row, URL
```

## Reading a repository without a clone

The worker used to keep a clone per app and check the release tag out beside it for every readiness check, deploy and release. A clone is slow to level, breaks when a tag moves or a fetch fails halfway, and costs disk per app. The code host answers most of what those jobs read, so the worker reads through its API instead, in four steps.

A `RepoView` (`action_platform.core.repo_view`, exported from `action_platform.abc`) is the files of a repository at one ref: `exists(path)`, `read_text(path)`, `list(dir)`, and `materialize()` for the rare caller that needs a directory. There are three:

| View | Reads | Used by |
|---|---|---|
| `LocalView(root)` | a directory on disk | the CLI, unchanged: every `Context` built from a path gets one |
| `HostView(host, repo, ref, at=sha)` | the host's tree of `at` in one request, each file once, cached in memory for the job; `materialize()` unpacks the archive of `at` into a temp dir | GitHub and GitLab (`ReadsTree`: `tree`, `archive`) |
| `CloneView(url, ref)` | a `--depth 1 --branch <ref>` clone without its `.git`, made on first use | Bitbucket, hosts without a tree API, apps without host credentials |

The deploy `Context` carries the view as `ctx.files`. `ctx.repo_root` still works for a plugin that has not moved: on the platform it is deferred, and the first read of it materializes the view. A plugin that reads through `ctx.files` costs one tree request and the files it opens; one that touches `ctx.repo_root` costs the release's archive. Whatever a view puts on disk is removed when the job's block ends. The tag is resolved with `git ls-remote`, and the host reads the commit it points at, so every URL is immutable and the response cache (`ResponseStore`) answers the next job with a conditional request.

| Phase | What moves off the clone | State |
|---|---|---|
| 1 | readiness: `ReleaseFiles.at_tag` gives the view, `ActionPlatform(files=view)` checks it | done |
| 2 | deploy: `DeploymentsService` ships the view at the tag; a target that builds reads `ctx.repo_root`, which unpacks the host's archive into a temp dir, removed after the job; no `.git`, which no built-in target or first-party plugin needs | done |
| 3 | release: `HostReleaser` takes the next version from the tags `git ls-remote` lists, the changelog from the host's compare (commits when the app was never tagged), bumps the version files in the view's archive with the code a local release runs and commits them through the host's git data (GitHub) or commits API (GitLab) on an open branch, or on `release/<version>` merged through a pull request into a protected one (`core/release/landing.py`, the same flow as the CLI); the tag and the release go through the API. A host without those APIs (Bitbucket), an app without host credentials or a repository with components releases on a clone made for that release and deleted after it | done |
| 4a | deploy without a version ships the release the head of the app's branch sits on, found with `git ls-remote` (`ReleaseFiles.head_release`); destroy and diagnose read `platform.toml` at that head (`ReleaseFiles.at_head`); the pages' snapshot after a release comes from the host; the security scan already reads manifests and lockfiles through the host; the worker removes on start every workspace directory no registered app points at and nothing touched for an hour (`services/workspace/cleanup.py`) | done |
| 4b | `Workspaces.scratch(id)` replaces the persistent clone. Configuration edits, install, commit, start branch, propose and open a pull request each clone the app's branch without blobs into a temporary folder, lay the drafts over it, capture what changed as drafts and delete the folder. Adoption checks a temporary clone. Checking out another branch only asks `git ls-remote`. The registry has no workspace path. Sync without host access reads only `git ls-remote`. The worker removes the old per-app clones on start | done |

## How credentials travel

```mermaid
sequenceDiagram
    participant M as Member (browser)
    participant W as apps/web
    participant A as action-platform-api serve
    participant DB as database
    participant G as Code host

    M->>W: Connect with GitHub
    W->>A: POST /api/v1/oauth/github/start
    A->>G: OAuth authorize → code
    G-->>A: access (+ refresh) token
    A->>DB: source_host (token AES-256-GCM)

    M->>W: Push / Release / Commit
    W->>A: POST /api/v1/apps/{id}/release {author}
    A->>DB: read token (refresh if expiring)
    A->>A: gate adds credentials · config.source_host = build_source_host(kind, token)
    A->>A: git_auth(): credential helper + GIT_AUTHOR_* via GIT_CONFIG_* / env
    A->>G: git push · REST create release
    A-->>W: result
    Note over A: nothing stored
```

1. A member connects a source host (OAuth through `/api/v1/oauth/…`) or pastes a token (`POST /api/v1/hosts`). The API seals it with AES-256-GCM (`apps/api/app/core/auth/crypto.py`, key derived from the auth secret through HKDF) and stores it in `source_host`.
2. An app remembers which host it uses (`app.source_host_id`). A repository URL is matched to a host by origin — scheme, host and port equal to the host's (`connection_origin` in `api/core/shared/credentials.py`: the stored base URL, else `github.com`, `gitlab.com` or `bitbucket.org`) — never by a substring, so `https://github.com.example.org/…` gets no host and no token.
3. On a push / release through `/api/v1`, the gate opens the token — refreshing it first through the OAuth app when it expired — and adds it to the request as `credentials {kind, token, username, base_url, owner, author_name, author_email}` before the call reaches the workspace route. The web app never sees a token.
4. The API rebuilds `config.source_host` with that token (`api/core/credentials.py: apply`) and wraps the git calls in `git_auth()`. The credentials go into a `contextvars.ContextVar` that `core/flow/git.git_env()` reads when it spawns git, so they belong to that request only — concurrent requests on other threads never see them and the process environment is never touched. Git receives them as a credential helper through `GIT_CONFIG_COUNT/KEY/VALUE`, so the token never lands in `.git/config` or on a command line, and the host's own helpers (keychain, `gh`) are cleared for that call. The helper is registered as `credential.<origin>.helper`, so git asks it only for the connection's origin: a clone, fetch, push or redirect to any other scheme, host or port gets no token and fails like an anonymous request, and the clone error names the origin the token is scoped to. A connection without a usable origin (an `other` host without a base URL) gets no helper.
5. REST calls with a credential (`providers/source/rest.py`, `core/service_access/http.py`, the API's `core/shared/http.py`, the registry checks) go through `core/destination.urlopen`. A redirect that leaves the origin is followed with only `accept` and `user-agent`, and a pagination link to another origin is refused. In the API and its workers, no such request (redirects included) reaches a non-public address unless `AP_ALLOW_PRIVATE_NETWORKS` admits it.
6. Nothing about the call is stored beyond the imported releases and pull requests.
7. A route that reaches an app's repository without passing the gate (the `/api/v1/projects/{project}/apps/{app}/…` routes: deploy targets, overlays, change runs) and every job that clones without request credentials still clone with the app's token: `Workspaces.scratch` runs the clone under `git_auth.for_entry(entry_id)`, which keeps the enclosing `git_auth` block when there is one and otherwise asks the resolver registered at startup (`AppHostCredentials`, in the API and in the worker) for the credentials of the app the registry entry belongs to; every path resolves an app's host through `FreshCredentials.for_app`, which falls back to the connected host the repository url belongs to after a reconnect. A private repository never depends on a route remembering to pass them.

## The web app's data

```mermaid
erDiagram
    user ||--o{ member : "belongs to"
    user ||--o{ session : has
    user ||--o{ account : "signs in with"
    organization ||--o{ member : has
    organization ||--o{ invitation : sends
    organization ||--o{ project : owns
    organization ||--o{ source_host : "connects"
    organization ||--o{ team : has
    organization ||--o{ template_source : adds
    organization ||--o| organization_setting : "commit identity"
    team ||--o{ team_member : has
    team o|--o{ project : owns
    project ||--o{ app : groups
    source_host o|--o{ app : "pushes with"
    app ||--o{ release : "imported"
    app ||--o{ pull_request : "imported"
    user ||--o{ api_token : "mints"
    api_token ||--o{ api_token_client : "used by"
    app {
        string registry_id "id on the Python API"
        string source_host_id
        datetime last_synced_at
    }
    api_token {
        string organization_id "null = every organization"
        string scope "read write release admin"
        string project_id
        string app_id
        datetime expires_at
        datetime revoked_at
    }
    source_host {
        string kind "github | gitlab | bitbucket | generic"
        string auth_kind "oauth | token"
        string token_encrypted
        string refresh_token_encrypted
        datetime expires_at
    }
    session {
        string active_organization_id
    }
    app ||--o{ job : "runs"
    app ||--o| app_config : "platform.toml"
    app ||--o{ draft : "pending edits"
    organization ||--o{ plugin_option : "plugin settings"
    job {
        string kind "sync release readiness deploy push import import_organization destroy destroy_project destroy_scope destroy_organization"
        string status "queued running done failed"
        text payload
        text result
    }
    plugin_option {
        string plugin "slug"
        string key
        text value
    }
```

`user`, `session`, `account`, `verification`, `device_code`, `organization`, `member`, `invitation` were created by better-auth and are now written by the API's `AuthService` (`apps/api/app/core/auth/`), with the same password hashes and cookie signatures so nothing had to be re-issued; `team`, `team_member`, `project`, `app`, `source_host`, `release`, `pull_request`, `template_source`, `organization_setting`, `api_token`, `api_token_client`, `audit_event` are the platform's, and `job`, `registry`, `draft`, `oauth_app`, `plugin_option`, `signing_key`, `app_config` the API's own (see [database](concept_database.md)). The web app has no database connection: every table is owned by the API (`apps/api/app/core/db/models/`, one module per context) and migrated by Alembic on boot (`AP_DATABASE_AUTO_MIGRATE`) or by the compose `migrate` service.

## Trust between web and API

The web app holds the session cookie the API signed and asks `GET /api/auth/session` who the caller is. Server-side, it calls the API over the private network at `AP_API`, on `/api/v1/*`, with the session cookie in `X-Session-Cookie`; the API decides as it does for any other caller. The shared secret `AP_API_TOKEN` guards the API's other routes (constant-time check; open paths `/api/version`, `/api/health`, the OpenAPI pages and `/.well-known/*`), and the web app does not use it. It is not an identity: `/api/apps/*`, which the gate rewrites `/api/v1/…/apps/{app}/…` to, answers only the caller the gate set and refuses the shared secret alone. The CLI, MCP and the browser reach the user-facing prefixes — `/api/v1/*` and `/api/auth/*` — through the platform's public address: the web app rewrites those paths to the API unchanged, and the API's gate identifies the caller (a JWT from `action-platform login` carrying user, organization, scope and reach, checked against its `api_token` row; or a session), then applies role ∩ scope ∩ reach before the call reaches a workspace ([API](use_api.md)).
