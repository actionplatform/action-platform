# `platform.toml`

The manifest at the root of a repository. The CLI, the git hooks, CI and the platform read it. Everything a project needs is declared in one file:

```toml
[project]
name = "orders"
type = "web"
stack = "python"
template = "fastapi"
ci = "github"
language = "python"
runtime = "python3.12"

[source_host]
kind = "github"
repo = "acme/orders"

[deploy]
target = "aws/lambda"

[services]
postgres = "aws-rds"

[gitflow.protection]
enforce = true
```

## Tables

| Table | Keys | Who reads it |
|---|---|---|
| `[project]` | `name`, `type` (web, static, worker, job, automation, library, cli, mobile, desktop, docs, plugin, empty, or any type a templates repository adds — it picks the default [scope kind](concept_scopes.md#kinds)), `stack`, `template`, `language`, `runtime` (the language runtime the app runs on, e.g. `python3.12`, `nodejs22.x`), `ci` (github, gitlab, jenkins, bitbucket), `description` | templates, CI scripts (`language` picks the setup/check commands), the overlays and builds (`runtime`), readiness, the web app |
| `[source_host]` | `kind` (github, gitlab, bitbucket, generic), `repo` (`owner/name`), `base_url` (self-hosted) | `init --push`, `releases create`, `pull-requests open` |
| `[release]` | `strategy = "semver"` (default), `changelog = "conventional"` (default) | `releases create` |
| `[deploy]` | `target` (`aws/lambda`, `aws/amplify` and `dokploy` from their plugins; `docker`, `pypi`, `npm`, `packagist`, `go` built in) plus target-specific keys | `deployments create`, `deployments rollback`, `deployments destroy`, `diagnose` |
| `[[deploy.targets]]` | one table per target: `name`, `kind`, `run_by`, `stages`, `observe`, and the options below | `deployments create`, `releases readiness`, the Deployments tab |
| `[[scopes]]` | one table per scope: `name`, `kind` (default: the kind of `[project] type`), `criticality` | `scopes`, `releases readiness`, `deployments create`, the Deployments tab |
| `[services]` | `<service> = "<provider>"`, e.g. `postgres = "aws-rds"`; `secrets = "platform"` enables [Secrets](concept_secrets.md), which the platform runs, with no template | `services add`, templates |
| `[links]` | `runbook`, `logs`, `metrics`, `docs`: each an `http(s)` URL; `[links.scopes.<scope>]` takes `logs` and `metrics` for one scope | the Operational links panel of the app Overview; the hosted platform refuses a manifest with another URL scheme or kind |
| `[components.<name>]` | `path` (default: the component's name) | `releases create -c <name>` — see [releases](concept_releases.md#components) |
| `[gitflow.merge]` | `<kind> = "merge" \| "squash" \| "rebase"`: the method a pull request of that branch kind (or `develop`) is merged with; what it does not name keeps the git-flow default | `pull-requests merge`, the platform's merges — see [git-flow](concept_git_flow.md#merging-a-pull-request) |
| `[gitflow.protection]` | `enforce` (`true`/`false`; absent follows the organization's default), `branches` (default: whichever of `main`, `master`, `develop` exist), `checks` (status checks always required, e.g. `["jenkins/ci"]`) | the platform, which applies and keeps the rules on the code host — see [git-flow](concept_git_flow.md#enforced-on-the-code-host) |

## Deploy targets

```toml
[[deploy.targets]]
name = "app-prod"
kind = "docker"
run_by = "jenkins"
job = "team/app-prod"
image = "ghcr.io/acme/app"
stages = ["prod"]
version_parameter = "RELEASE_TAG"
```

| Key | Meaning |
|---|---|
| `name` | unique within the app; defaults to `kind` |
| `kind` | where the version goes: `aws/lambda`, `aws/amplify`, `dokploy`, `pypi`, `npm`, `docker`, `packagist`, `go`, or a kind a plugin adds |
| `run_by` | who deploys: `platform` (default), `github_actions`, `gitlab_ci`, `bitbucket_pipelines`, `manual`, or a CI server by its runner's name — `jenkins`, which `apx-jenkins` brings |
| `stages` | the names of the scopes the target serves; empty means every one. With exactly one entry it is also the scope of every observed build |
| `observe` | `true` or `false`. `jenkins` and `manual` are observed by default (`observe = false` makes a Jenkins job dispatched); `observe = true` makes a `github_actions`, `gitlab_ci` or `bitbucket_pipelines` target observed. Refused on `run_by = "platform"` |
| `workflow` | the workflow file a dispatched or observed `github_actions` target runs |
| `job` | the Jenkins job path, `team/app` or `team/app/main` |
| `version_parameter` | the Jenkins build parameter that carries the release when the build's ref is not a release tag; required on a dispatched Jenkins target |
| `stage_parameter` | the Jenkins build parameter that carries the scope of an observed build |
| `stale_after` | minutes a deployment of the target may stay queued or running before the deployments list flags it `stale`; 60 when left out |
| `gates` | names of jobs of a dispatched workflow that check against an outside service; a deploy may skip them with a reason — see [gates](concept_deployments.md#gates-of-a-dispatched-workflow) |
| `package` | the project on `pypi`, `npm` and `packagist` (`vendor/name`) |
| `image` | the image on `docker` |
| `module` | the module path on `go` |
| `registry` | overrides the registry the scope's criticality pairs with |
| `component` | limits the target to one [component's](concept_releases.md) tags |

Observed and dispatched targets are explained in [deployments](concept_deployments.md#targets-and-executors).

## Scopes

```toml
[[scopes]]
name = "prod"
kind = "web"
criticality = "high"
```

`kind` is `web` (default), `job`, `worker`, `static` or `library`; `criticality` is `test`, `low` (default), `medium`, `high` or `critical`. No `[[scopes]]`, no deploy: `action-platform scopes list` lists them. What a scope accepts is in [scopes](concept_scopes.md).

`LAST_VERSION` next to it holds the current version; `CHANGELOG.md` is generated.


## On the hosted platform

The platform keeps these tables itself (`app_config`, one row per app): every release, deploy, pull request and the app's pages read from there, and the app's Settings edits there — saving takes effect at once, no commit. The first time an app is seen, its `platform.toml` seeds the record. Between syncs the record is what counts; on every **Sync** the file in the clone is compared with the one last imported or exported and, when it changed in the repository — a target added in a pull request, say — the file replaces the record. Edit either side; the last one to change wins at the next sync. **Export to repository** writes the record back as `platform.toml` in the clone (a pending change to commit), for the CLI, the git hooks and the repository's CI, which keep reading the file. Applying a cloud overlay or adding a service still writes files into the clone, and the `[deploy]` / `[services]` they produce are copied into the record.

Unknown keys are not rejected: a typo is ignored rather than refused. Check what was read with `action-platform scopes list` (scopes), `action-platform releases readiness` (targets) or, on the platform, the app's Settings › Deploy.
