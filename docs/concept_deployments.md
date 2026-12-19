# Deployments

A deployment is a release arriving at a scope: a Lambda stack, a Dokploy application, PyPI, a container registry. This page is the model behind the Deployments tab, `action-platform deployments create` and `POST /api/v1/apps/{id}/deploy` — what a target is, who executes a deploy, what the platform records about it and how it knows the version really got there. For how the cloud trusts the platform without keys, read [identity](concept_identity.md).

```mermaid
flowchart LR
    R[release vX.Y.Z] --> P[platform worker]
    R --> A[GitHub Actions]
    R --> J[Jenkins]
    P -->|aws/lambda| L["stack …-prod"]
    A -->|pypi| Y[PyPI]
    A -->|docker| G[GHCR]
    J -->|docker| G
    L & Y & G --> D[(deployment)]
    D -->|verify| V{version there?}
```

## One rule

**A deployment always references a release.** Whatever runs anywhere — the worker, a workflow, a Jenkins job, a person's terminal — it ships a tag `vX.Y.Z` (or `<component>/vX.Y.Z` for a component), never a branch or a working tree. A pipeline that publishes from a branch without naming a release — neither the tag it built nor a version parameter (below) — is a CI run, not a deployment, and the platform does not record it as one. What runs in the cloud is therefore always reproducible from the tag alone. Cutting a release is in [releases](concept_releases.md). A deploy names it by tag (`api/v0.98.1`) or by its bare version (`0.98.1`) when only one component released that version; two components at the same version make the bare version ambiguous and the deploy asks for the tag.

**A deploy is dispatched, never started by a release or a tag.** The deploy starts only when the platform dispatches the target's workflow with `workflow_dispatch` (inputs `version`, without the `v`, and `registry`) on an existing release tag. A workflow triggered by `release: published` or `push: tags` starts a deploy by creating a release, which breaks the rule: never write one. A pipeline that still triggers on a release or a tag push keeps deploying on its own, so mark it `observe = true` or move it to `workflow_dispatch`; readiness warns about each one (`deploy.workflow`).

## Targets and executors

Two things that used to be one:

- the **target** is *where* the version goes — `aws/lambda`, `pypi`, `docker`, `npm`, `packagist`, `go`, …;
- the **executor** is *who* does the work — the platform's worker, a GitHub Actions workflow, a Jenkins job, or a person.

An app declares its targets in `platform.toml`, each with its executor:

```toml
[[deploy.targets]]
name = "lambda"
kind = "aws/lambda"
stages = ["dev", "prod"]
run_by = "platform"

[[deploy.targets]]
name = "pypi"
kind = "pypi"
run_by = "github_actions"
workflow = "publish.yml"
package = "action-platform"

[[deploy.targets]]
name = "ghcr"
kind = "docker"
run_by = "jenkins"
job = "team/app/publish"
image = "ghcr.io/actionplatform/api"
```

`run_by = "platform"` is the target the worker deploys itself through a plugin (below). `github_actions`, `gitlab_ci` and `bitbucket_pipelines` are *dispatched*: the deploy starts the target's `workflow` on the release tag with two inputs, `version` and `registry` — the registry the kind pairs with the scope's criticality: a `test` scope publishes to TestPyPI or the npm `next` dist-tag, any other to the registry itself; the scope's name is yours — follows the run in the job log until it ends, then asks the destination whether the version arrived — the pipeline publishes with its own credentials (trusted publishing, OIDC), the platform decides when and to which scope, and no registry token reaches it. `jenkins` is *observed* by default: the platform reads the builds of the job named on the target, turns each one that shipped a release into a deployment record, and verifies the version at the destination; with `observe = false` it is dispatched too ([below](#dispatched-jenkins-jobs)). `manual` is observed too: a person records what they shipped. `observe = true` on a `github_actions`, `gitlab_ci` or `bitbucket_pipelines` target makes it observed as well — for a pipeline that keeps deploying on its own, on a release tag: its runs are imported on **Sync** and verified, and a platform deploy never dispatches it (`observe` on a `platform` target is refused). The platform never runs an observed target: a deploy whose only matching targets are observed is refused with the executor named — `app-prod is deployed by jenkins; the platform records it, it does not run it` — followed, when a target the platform runs starts the same `job` or `workflow`, by that target and its scopes to deploy instead, and by the reminder to sync the deployments once the pipeline ran (`deployments list --sync`, `deployments_list(sync=true)`). `stages`, when present, limits a target to some scopes; `registry` on the target overrides the pairing. The registry kinds `pypi` (`package`), `npm` (`package`), `docker` (`image`), `packagist` (`package`, `vendor/name`) and `go` (`module`) are built into the core; other kinds come from plugins. The single `[deploy] target = "aws/lambda"` form is still read as one target named after its kind, run by the platform.

## The record

Every delivery is a row in `deployment`, whoever executed it:

| Field | What |
|---|---|
| `target`, `kind`, `stage` | which target of the app, and the scope it went to (`stage` holds the scope's name) |
| `version`, `sha` | the release — required |
| `status` | `queued` → `running` → `success` or `failure` → `verified`; `unverified` when the run succeeded but the destination did not list the version, asked again on **Sync**; a [step by step](#step-by-step) deploy adds `awaiting_approval`, `paused`, `rolling_back`, `rolled_back` and `aborted` |
| `executor` | `platform`, `github_actions`, `gitlab_ci`, `bitbucket_pipelines`, `jenkins`, `manual` |
| `job_id` / `ci_run_id` | the worker job or the CI run that did it — the app's Pipelines tab shows the pipeline, this row shows the result |
| `url`, `actor`, `error`, `started_at`, `finished_at`, `verified_at` | where to look, who, why it failed, when |
| `release_id` | the release row of that version, linked when the platform knows it |

How a row is born depends on the executor:

| Executor | Source |
|---|---|
| `platform` | the worker writes it as the `deploy` job runs |
| `github_actions`, `gitlab_ci`, `bitbucket_pipelines` | the worker writes it as the `deploy` job dispatches the workflow and follows the run; a run of the same workflow started outside the platform on a release tag is imported on **Sync** unless the platform already recorded that version; with `observe = true`, every run on a release tag is imported and none is dispatched |
| `jenkins` | the builds of the target's `job` — version from the build's tag or parameter, scope from a parameter or the target's only stage ([below](#observed-builds)); with `observe = false`, the worker writes it as the `deploy` job starts the build and follows it |
| `manual` | `POST /api/v1/projects/{p}/apps/{a}/deployments`, `action-platform deployments record`, the `deployments_record` tool |

## Observed builds

A Jenkins job that deploys on a release often checks out a branch and receives the release as a build parameter, so the build's git ref names no release. Two optional keys on an observed target read the parameters instead:

```toml
[[deploy.targets]]
name = "app-prod"
kind = "docker"
run_by = "jenkins"
job = "team/app-prod"
image = "ghcr.io/acme/app"
stages = ["prod"]
version_parameter = "RELEASE_TAG"

[[deploy.targets]]
name = "app"
kind = "docker"
run_by = "jenkins"
job = "team/app"
image = "ghcr.io/acme/app"
version_parameter = "RELEASE_TAG"
stage_parameter = "ENV"
```

- **Version.** The ref the build checked out wins when it is a release tag. Otherwise the value of `version_parameter` is the release: `v1.2.3`, `1.2.3` or `<component>/v1.2.3`. On a target with a `component`, a bare version is that component's; another component's tag is ignored. A build whose parameter names no release is not recorded.
- **Scope.** The value of `stage_parameter` when the build has it; otherwise the target's single entry in `stages` when it lists exactly one — the one-job-per-environment setup; otherwise the row has no scope. A run whose scope the target does not list in `stages` is not recorded on it, and the next sync removes the rows an earlier sync recorded that way — two targets on one job that tell scopes apart by `stage_parameter` each keep only the runs of their own scope.

Runs imported from a dispatched target carry no parameters, so their scope comes from a single entry in `stages` alone. Without the keys, a build is recorded only when it checked out a release tag, as before.

## Dispatched Jenkins jobs

A Jenkins job that already does the whole deploy — migrations, several destinations, its own checks — can be started from the platform instead of only watched. The platform is the button and the record; Jenkins keeps every credential.

```toml
[[deploy.targets]]
name = "lambda-prod"
kind = "aws/lambda"
run_by = "jenkins"
observe = false
job = "team/app-prod"
version_parameter = "RELEASE_TAG"
stages = ["prod-lambda"]

[[deploy.targets]]
name = "container-prod"
kind = "dokploy"
run_by = "jenkins"
observe = false
job = "team/app-prod"
version_parameter = "RELEASE_TAG"
stages = ["prod-container"]
```

- **Start.** A deploy calls the job's `buildWithParameters` with `version_parameter` set to the release tag and nothing else, with the credentials of the Jenkins server connected to the app (Connect → Pipelines, then the app's Settings › CI) — never the source host's token. `version_parameter` is required.
- **Follow.** The job log shows the queue item becoming a build number, each pipeline stage as its status changes (`wfapi/describe`) and the build's result. A build cancelled in the queue fails the deploy at once.
- **Result.** The build's result is the deploy's: `SUCCESS` records `success`, anything else `failure`, and the row links to the build. The destination is asked later, on **Sync**, when the kind can answer.
- **One build, several scopes.** Dispatched targets on the same `job` without a `stage_parameter` are one build: a deploy to any of their scopes starts the job once and records a deployment for each target on its own scope.
- **Both ways in.** A build the job's own trigger started (a webhook on a release) is still imported on **Sync**, unless the platform already recorded that version for the target.
- **Long builds.** The worker keeps a running job's lock fresh, so a build that takes longer than the five-minute reaper window is not handed to another worker.
- **Approval first.** When the scope's [approval policy](concept_approvals.md) holds the deploy, the deployment waits in `awaiting_approval` before the job is started: Jenkins (or a GitHub Actions workflow the platform dispatches) runs only after the request is approved, and never when it is rejected, expires or is cancelled.
- **A worker that dies mid-follow.** The run a dispatched target started — its job, what the CI answered, then its number and link — is stored on the job as soon as it is known, and the deployment links to the run while it runs. The reaper queues such a deploy again and the next worker follows that run to its result instead of starting another; a deploy lost before its run was known fails with `the worker restarted before the run was known; redeploy`. On `SIGTERM` the worker claims nothing more and a deploy following a run hands its job back to be followed again.

## Verified at the destination

A green pipeline says the job finished, not that the version is there. Every target kind knows how to check its destination for one version — `pypi` asks `pypi.org/pypi/<package>/<version>/json`, `docker` asks the registry for the tag's manifest, `npm` asks the registry, `packagist` looks for the version among those `repo.packagist.org/p2/<package>.json` lists, `go` asks the module proxy for `proxy.golang.org/<module>/@v/v<version>.info`, `aws/lambda` reads the stack's deployed version — and a deployment becomes `verified` when the check passes. The check runs after the executor reports success and again on **Sync**; a `success` that never verifies is shown as such.

## Stages

A deploy goes to a **scope**: a name, a kind and a criticality you create on the app's **Scopes** tab ([scopes](concept_scopes.md)). Deploy targets receive the scope's name as their *stage*, which is why the record, the API and `[[deploy.targets]] stages` still use that word. No scope, no deploy: nothing is called `dev` or `prod` unless you name it so. Each scope is a separate deployment of the same repository — on `aws/lambda`, a separate CloudFormation stack named `ap-<org>--<app>--<scope>` — with its own history, its own URL and its own last deployed version. A scope receives whatever release its criticality accepts: one may run `1.4.0` while another is still on `1.3.2`, and nothing forces an order between them.

One deploy at a time per scope. Each deploy and each rollout step holds the lock of its app and scope while it runs; a second deploy to the same scope is accepted, queued, and starts when the first one, or the rollout still running there, has finished. Other scopes are free, unless their target names the same stack: a target whose `lock_key` answers a key for the scope ([plugins](contribute_plugins.md#providers)) also holds the lock of that key, so deploys of different apps or scopes to one stack wait for each other the same way. The rule exists because two `sam deploy` on the same stack would corrupt its state. A rollout that is paused or waits for approval still refuses a new deploy with `409` until it is promoted, resumed or aborted.

## What is deployed

A deploy ships a release, never a working tree. The worker checks the tag `vX.Y.Z` out, builds and deploys that commit, and puts the branch back afterwards. Without a release there is nothing to deploy: the web lists the releases of the app, the CLI takes `--version` or the tag HEAD sits on, the API takes `version` in the body — anything else is refused. What runs in the cloud is therefore always reproducible from the tag alone. Cutting a release is in [releases](concept_releases.md).

## Targets run by the platform

A target with `run_by = "platform"` — or the single `[deploy]` form:

```toml
[deploy]
target = "aws/lambda"
region = "us-east-1"
```

— is a plugin — `aws/lambda` comes from [apx-aws](https://github.com/actionplatform/apx-aws), bundled in the API image — and it brings three things: a **cloud overlay** for the templates (the SAM template, a deploy workflow, a `/health` route, an adapter per language) applied by the app's **Settings › Deploy → Deploy target** or `action-platform cloud set`; the **deploy steps** (`preflight`, `create`, `deploy`, `switch_traffic`, `delete`); and, when it needs settings, the **options** an organization fills in under Connect → Cloud (or the card of its kind) → Configure. The platform passes every option to the deploy as `AP_<PLUGIN>_<KEY>` — for `aws/lambda`, `AP_AWS_LAMBDA_ROLE_ARN` — with `AP_APP=<org>/<project>/<app>`, so the repository only needs `target`; a value under `[deploy]` in the repository still wins, except that a `url` option there must match the organization's connection — a repository never points the organization's credential at another host ([options](use_plugins.md#options)). The plugin contract is in [writing a plugin](contribute_plugins.md), the overlays in [templates](concept_templates.md).

## Readiness

Before anyone presses Deploy, a release knows whether it can reach a scope. Right after a release is cut on the platform, the deploy worker runs a `readiness` job for every scope of the app at the release tag and stores the answer per release and scope; **Re-check** on the release page runs it again, `action-platform releases readiness --scope <scope> --version X.Y.Z` runs it on a machine. Nothing is built or changed: the checks look, they do not act.

Two levels run today. **Static** checks come from the core and look at the repository at the tag. **Target** checks come from each deploy target's `readiness(ctx)`. A target that raises becomes one failed check (`target.readiness`); a target with nothing to say adds none.

| Check | Level | Blocks when |
|---|---|---|
| `deploy.stage` | static | the scope is not one of the app's scopes |
| `release.tag` | static | no release, or a tag that is not `v1.2.3` or `<component>/v1.2.3` |
| `scope.release-shape` | static | the scope's criticality does not accept the release shape ([scopes](concept_scopes.md#what-a-scope-accepts)) |
| `scope.freeze` | static | a [freeze window](concept_freezes.md) of the organization or the project is on now and holds the scope's criticality and the app; checked when the deploy is asked for and when the readiness is read, never stored with the release; forcing does not pass it |
| `deploy.targets` | static | no target the platform runs or observes for the scope |
| `manifest.<file>` | static | a manifest the release process rewrites (`pyproject.toml`, `package.json`, `Cargo.toml`, `composer.json`, `manifest.json`, `pom.xml`) does not declare the tag's version |
| `lockfile.<file>` | static | warning only: a manifest has no lockfile beside it |
| `tool.sam`, `tool.aws`, `template.present`, `stack.name`, `aws.credentials`, `template.boundary`, `stack.state`, `aws.permissions`, `template.valid` | `aws/lambda` | the SAM or AWS CLI is missing, the overlay is not applied, the credentials fail, the template lacks the connected account's boundary and role path, the stack is mid-operation or failed (a failed first creation is a warning: the deploy deletes it), the deploy role lacks a permission the template needs (simulated with `iam:SimulatePrincipalPolicy` against the stack, the function, its log group, the execution role and every public layer the template references), or `sam validate --lint` fails |
| `dokploy.settings`, `dokploy.credentials`, `image.published`, `dokploy.application` | `dokploy` | the URL, API key or image is not set, Dokploy refuses the key or cannot be reached, or `<image>:<version>` is not in the registry yet; `dokploy.application` only warns (the application does not exist yet and the deploy creates it, or several share the name) |
| `ci.reachable`, `ci.workflow` | dispatched CI targets | the CI cannot be reached, or the workflow or job is not found |
| `deploy.workflow` | dispatched GitHub Actions targets | warning only: the target's workflow file also triggers on `release` or a tag `push`, so a release starts a deploy the platform did not dispatch; give it `workflow_dispatch` with the inputs `version` and `registry` |
| `destination.version`, `destination.reachable` | `pypi`, `npm`, `docker`, `packagist`, `go` | the version is already at the destination; the registry cannot be reached (warning) |

Observed targets are listed in `deploy.targets` as `app-prod (observed, jenkins)`, so an app deployed only by Jenkins or by hand is not blocked for having no target the platform runs. Each observed target whose kind has an installed provider runs its own checks, but they inform and never block: every one of them is a warning, since the platform will not run that deploy, and a registry reports a version already at the destination as the expected state, not as a conflict. A kind with no provider installed adds no target checks.

Each check carries an id (`aws.permissions`, `manifest.pyproject.toml`), a level, a severity — `error` blocks, `warning` informs — a detail and, when it fails, a fix. The verdict per scope is **Deployable** (no blocking failure), **Blocked** or **Checking**. Releases shows the verdict per scope, the release page lists the checks, the deploy form loads them for the release and scope picked and refuses to proceed while blocked unless *Deploy anyway* is ticked; the API does the same — `POST apps/{id}/deploy` answers `409` with the blocking checks unless the body says `force: true` with a `reason`. Forcing takes `project.manage` (owner, admin, maintainer; `403` for a deployer); the reason is kept on the deployment (`force_reason`) and on its job. On a scope of criticality `medium` or above a deploy names its `version` (`400` without), of a release the platform knows (`409`: sync first), and a release never checked there is checked first: the deploy queues its readiness check and answers `409` with code `readiness_pending` until the check passes, so a candidate never reaches such a scope unchecked. On `test` and `low` scopes a release never checked passes the gate and its check is queued with the deploy. During a freeze, `POST apps/{id}/deploy` (dry runs too) answers `409` with code `frozen` and the `scope.freeze` check naming the windows and when the last one lifts, in the organization's time zone. A **hotfix** release (cut from a `hotfix/*` branch) is not refused: it opens an [approval request](concept_approvals.md) from the deploy policy of the scope's criticality, and the deployment waits in `awaiting_approval` until that policy's approvers approve it ([step by step](#step-by-step)). Forcing never passes a freeze: a forced deploy answers the same `409` with code `frozen`, and the deploy form offers no *Deploy anyway* while `scope.freeze` fails. Two further levels are named but not run yet: `plan` (a change set, a dry build) and `proof` (a deploy to `dev` verified at the destination) — a green readiness does not prove the code compiles.

### Gates of a dispatched workflow

A target run by the repository's CI (`run_by = "github_actions"` and the like) may name jobs of its workflow that check against an outside service, such as a smoke test on a partner's homologation API:

```toml
[[deploy.targets]]
name = "pypi"
kind = "pypi"
run_by = "github_actions"
workflow = "publish.yml"
package = "my-lib"
gates = ["integration"]
```

`action-platform deployments create --skip-gate integration --reason "partner API down" --yes` (the MCP `deployments_create` parameter `skip_gates`, the API body `skip_gates`) dispatches the workflow with the extra input `skip_gates` (`integration`); the workflow declares that input and skips the job itself, for instance `if: ${{ !contains(inputs.skip_gates, 'integration') }}`. A gate the target does not declare is refused. The input is sent only when a gate is skipped. On the platform, skipping takes `project.manage` (owner, admin, maintainer; `403` for a deployer) and a reason (`400` without); the reason is kept in `force_reason` and the gates in `skipped_gates`, on the deployment and on its job.

When a dispatched run fails, the result names the failed jobs and its `failure` says `gate` when only declared gates failed (a job named like the gate, or whose name before ` / ` is the gate) and `package` when another job did.

## Preflight

**Run preflight** (`dry_run: true`, the default of the API body; `--dry-run` on the CLI) runs the target's checks and stops: the credentials can be obtained, the template renders, the toolchain is there. Nothing in the cloud changes. It answers on the request: no job is queued, the scope is not occupied and nothing is added to the history. Run it after connecting a new target or a new account; a deploy runs the same checks first anyway. Readiness is the same idea moved earlier — to the release, for every scope, stored — with more to say (permissions, the destination's state, the manifests).

## A deploy as a job

On the platform a deploy never runs on the request: the API answers `202` with a job id and the worker does the work.

| Step | Where | What |
|---|---|---|
| 1 | API | role ∩ token scope ∩ reach (`app.release`), no live deploy for the scope, record whether the caller manages the organization |
| 2 | API | job `deploy` queued; the row is in the history at once |
| 3 | worker | claims the job, opens the clone, checks the tag out |
| 4 | worker | mints the app's identity token (`org:…:project:…:app:…`, the scope as `stage`, `org.manage` when step 1 said so) |
| 5 | target | preflight, then build and deploy with credentials obtained from the token — on AWS the connected account's deploy role, scoped to the app by the token's session tag |
| 6 | worker | result (URL, stack) or error on the job; the history row updates |

A job is one row in `job`: kind, status (`queued` → `running` → `done` or `failed`), payload, attempts, result or error. On PostgreSQL the enqueue sends `NOTIFY ap_jobs` and a worker listening on that channel claims within milliseconds; elsewhere it polls every two seconds. A live worker refreshes its job's lock every minute; one that dies mid-job leaves it `running` until the reaper — five minutes after the last refresh, or two after the worker's last heartbeat — puts it back in the queue with `worker lost` (a deploy follows its stored run again, or fails when it stored none); a job that ends `failed` fails its deployments still running, and the reaper settles any such row a job left behind; a job that crashes is tried at most three times, 30 s and then 60 s apart; a job the platform refused — a missing tag, a target that said no — fails at once. The status the web shows is the row's. The tables are in [database](concept_database.md), the code path in [architecture](contribute_architecture.md#a-deploy-end-to-end).

## Strategies

A deploy picks a **strategy**: how the new release replaces the one running. The core owns the strategies and the plan of each; the target only does the small steps. `POST …/deploy` takes `strategy`, `strategy_config` and `safety`; without them the strategy is `recreate`, which is the deploy described above, unchanged.

| Strategy | Config (defaults) | Plan | Needs |
|---|---|---|---|
| `recreate` | — | `deploy_new` (the target's own `deploy`) → `retire_old` (skipped when the target has no such operation) | nothing |
| `rolling` | `batch_percent` 25 (1–100), `pause_seconds` 60 | `replace` a batch, pause, … until 100% | `replace` |
| `blue_green` | `bake_seconds` 300, `keep_old_seconds` 0, `block_size` 10 (1–100; 100 moves all traffic at once), `swap_interval_seconds` 60, `monitored` true, `max_failures` 0 | `deploy_new` at weight 0 → `health` → `shift` `block_size`, then per swap pause `swap_interval_seconds` → `health` (when `monitored`) → `shift` the next block, until 100 → bake → keep old → `retire_old`; `max_failures` failed `health` steps are recorded as `health_tolerated` events and the plan goes on | `deploy_new`, `health`, `shift`, `retire_old` |
| `canary` | `steps` `[{weight, pause_seconds}]`, default 5/300, 25/300, 50/300, 100/0; the last weight is 100 | `deploy_new` at weight 0 → per step `shift` weight → pause → `health` → `retire_old` | `deploy_new`, `shift`, `health`, `retire_old` |
| `shadow` | `duration_seconds` 600 | `deploy_new` at weight 0 → `mirror` on → pause → `health` → `mirror` off → `retire_old` with `retire = "new"`: the shadow copy goes, the old version keeps serving | `deploy_new`, `mirror`, `health`, `retire_old` |

**Safety** applies to any strategy: `auto_rollback` (true) runs `rollback` when a `health` step fails and the target offers it; `manual_approval` (false) adds an `approval` step — set by the platform, whatever the request sent, when the scope's [approval policy](concept_approvals.md) holds the deploy; a request can turn it on, never off — before the first traffic step (`shift`, `replace` or `mirror`; before `deploy_new` for `recreate`); `skip_approval_on_first_deploy` (false) skips that `approval` step when the rollout finds a first deploy (the new version already serves all traffic and nothing was deployed to the target and scope before), with the reason `first deploy: approval skipped by the target's safety settings`; with it off the approval is still asked; `bake_seconds` (0) waits before the old version is retired. `GET /api/v1/deploy-strategies` serves every strategy with its `config_schema` and `needs`, and the `safety_schema`.

A target supports a strategy when it runs it natively or offers every operation the plan needs ([operations](contribute_plugins.md#deployment-strategies)). A target that offers nothing supports `recreate` only. `GET …/scopes/{scope}/strategies` answers per strategy `supported`, `native`, `missing` and `reason` for the targets the platform runs on the scope. The readiness check `deploy.strategy` blocks a strategy the targets cannot run, naming the missing operations; a re-check with `strategy` in the body runs it, and the deploy job refuses the same case before anything changes.

### Step by step

A deploy that is not plain `recreate` stores its plan on the deployment when it starts — one `deployment_step` row per step (`position`, `kind`, `params`, `status`, `attempts`, `not_before`, `started_at`, `finished_at`, `result`) — and the deploy worker runs one `deploy_step` job per step. Each job runs the current step, stores its result and queues the next. A pause sets `not_before` and queues the next job for then; no worker sleeps. A step whose worker died while it was `running` is asked for its `status` first and the operation is called again only when the target cannot say. A target that runs the strategy natively gets one `native` step: `run_native` once, then `status` every 15 s until it ends.

| Deployment status | When |
|---|---|
| `running` | a step runs or a pause waits |
| `awaiting_approval` | the `approval` step waits for its [approval request](concept_approvals.md) |
| `paused` | someone paused it; nothing runs until resume |
| `rolling_back` | a health check failed with `auto_rollback`, or an abort, and the target rolls back |
| `success`, `failure` | the plan ended, or a step failed without a rollback |
| `rolled_back` | the rollback after a failed health check ended |
| `aborted` | someone aborted it: rolled back when the target can, otherwise stopped as it was, with what is live in the answer |

Step statuses: `pending`, `running`, `waiting`, `succeeded`, `failed`, `skipped`, `cancelled`. While a deployment is running, paused, waiting for approval or rolling back it holds its scope: another deploy there answers `409`.

| Route (under `/api/v1/projects/{p}/apps/{a}`) | Does |
|---|---|
| `GET deployments/{id}/steps` | the steps in order |
| `GET deployments/{id}/events` | what happened and who did it — started, awaiting approval, approved, promoted, paused, resumed, rolling back, and the end; the same events are in the app's activity |
| `POST deployments/{id}/promote` | approve the waiting `approval` — as a decision on its approval request, with the same rules as `POST approvals/{id}/approve` — or skip the current pause; `abort` cancels the request |
| `POST deployments/{id}/pause`, `…/resume` | hold and continue the plan |
| `POST deployments/{id}/abort` | stop: roll back when the target offers `rollback` and something changed, otherwise stop and say what is live |

The controls need the same permission as a deploy (`app.release`) and answer `202` when they queued a step, `200` otherwise, with the deployment and its steps.

## History

**Deployment history** lists the app's deployments newest first, one block per target: status, scope, type (Deploy, Tear down), version, executor, duration, who, when. For targets the platform runs it is the list of `deploy` and `destroy` jobs; for the others it is what the importers recorded, linked to the run that did it. A row expands into the summary, the full log, the run id, timestamps and **Redeploy**, which queues the same release to the same scope again. A failed row keeps the error and the log; nothing is deleted from the history when a stack goes away. `GET /api/v1/jobs?app=<registry id>&kinds=deploy,destroy&page=&per=` is the same list, paged (`jobs/page` answers too, deprecated). From a terminal, `action-platform deployments list [--app <id or name>] [--sync]` prints each target with what arrived at it (`--sync` asks the observed pipelines first), and `action-platform admin jobs logs <job> [--follow]` prints what the worker wrote for a job (`action-platform deployments logs` for a deployment).

## Redeploy and rollback

Deploying an older release to a scope is the rollback: pick it in the Deploy card, or **Redeploy** on its row in the history. There is no separate state to restore; the tag is the state. A deploy of a release older than the one the scope runs answers to the `rollback` row of the [approval policy](concept_approvals.md), not to the row of the scope's criticality. `action-platform deployments rollback --scope prod --yes` from the CLI is, without a platform link, the target's own undo — on `aws/lambda` a CloudFormation `rollback-stack` to the previous stack state, which cannot name a version; naming a version is refused there and a deploy of that release does the job.

## Leaving the cloud

Deleting an app offers **Also tear down `<target>`** (`?cloud=true`): the API queues a `destroy` job, the worker runs the target's `delete` for every scope — `sam delete` of each stack, with the execution role it created; only then the app leaves the platform. A failure leaves the app in place with the error on the history (*Tear down*). Deleting a project with **Delete stacks on the cloud** does the same for every app in one `destroy_project` job; the card says *Tearing down* meanwhile. `action-platform deployments destroy` is the CLI's version for one target of the repository you are in; on a [linked project](use_cli.md#on-a-linked-project) (since 0.68.0) it asks the platform, which queues a `destroy_scope` job for that scope — every target serving it, or the one named — keeps the scope, and lists it in the history as *Tear down*.

Deleting without the option removes the app from the platform only; the stacks keep running, and the repository's own CI, when the overlay installed one, can still deploy on its own. Deleting the repository on the host is a separate checkbox of the same dialog — [web](use_web.md#deleting).

## Related

[Identity](concept_identity.md) — how the deploy gets credentials · [releases](concept_releases.md) — what a deploy ships · [pipelines](use_web.md#pipelines) — the runs the observed executors come from · [templates](concept_templates.md) — the cloud overlays · [plugins](use_plugins.md) — configuring a target · [troubleshooting](start_troubleshooting.md) — when a deploy fails.
