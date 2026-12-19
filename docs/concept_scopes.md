# Scopes

A **scope** is where a release is deployed. It has a name, a kind and a criticality — nothing else. A release exists without any scope — it is a tag, cut from a branch — but a deployment never exists without one: *deploy release X to scope S*. **No scope, no deploy.** Criticality is the rule that says which releases a scope may take.

Scopes replace the fixed `dev` / `prod` stages. An app starts with none and gets as many as it needs, each with its own criticality.

## Why

- `dev` and `prod` say *where*, never *how much it matters*. A staging that a customer demos from and a scratch environment nobody depends on are both "dev" today, and get the same rules.
- The rule "a deploy ships a release" needs a second half: *which* release may reach *which* place. That half lives on the scope, as its criticality.
- Apps of different kinds deploy the same way but are operated differently: a web API, a scheduled job, a queue worker, a static site. The scope carries the kind so the platform can verify and diagnose each the right way.

```mermaid
flowchart LR
    B["branch"] -->|release| R["Release<br/>tag · shape: candidate · stable · hotfix"]
    R -->|deploy| S1["Scope dev<br/>web · test"]
    R -->|deploy| S2["Scope staging<br/>web · low"]
    R -->|deploy| S3["Scope prod-br<br/>web · high"]
    R -->|deploy| S4["Scope prod-eu<br/>web · critical"]
    R -->|deploy| S5["Scope nightly<br/>job · low"]
    S1 & S2 & S3 & S4 & S5 --> D[("deployment<br/>release × scope")]
```

## Definition

| Field | Meaning |
|---|---|
| `name` | unique within the app: `dev`, `staging`, `prod-eu`, `nightly-jobs` |
| `kind` | what runs there: `web` (answers HTTP), `job` (runs to completion on a schedule or a trigger), `worker` (consumes a queue), `static` (files behind a CDN), `library` (published to a registry, nothing runs) |
| `criticality` | `test` · `low` · `medium` · `high` · `critical` — see below |

An app has as many scopes as it needs, each with its own kind and criticality — nothing ties them to a ladder of names:

| App `orders-api` | kind | criticality |
|---|---|---|
| `dev` | web | test |
| `staging` | web | low |
| `prod-br` | web | high |
| `prod-eu` | web | critical |
| `nightly-reconcile` | job | low |

Two scopes may share a criticality (`prod-br` and `prod-eu` could both be `critical`) and a criticality may be absent (an app with only `dev` and `prod`). The rules below read the app's scopes as they are.

A scope belongs to an app. Two apps never share a scope. Where the release goes — the target, its region, its credentials — stays in the app's `[deploy]` configuration; the scope is the name the target receives as its stage.

## Criticality

| Value | Name | Definition |
|---|---|---|
| `test` | Test | No production use. Nobody depends on it. |
| `low` | Low | Little impact; downtime is tolerable. |
| `medium` | Medium | Affects processes, but a manual alternative exists. |
| `high` | High | Affects important operations and many users. |
| `critical` | Critical | Essential to the business: stops operations, causes financial loss or legal risk. |

Criticality is ordered: `test < low < medium < high < critical`.

## What a scope accepts

```mermaid
flowchart LR
    subgraph shapes[Release shape]
        C["candidate<br/>1.4.0-rc.2"]
        ST["stable<br/>1.4.0"]
        H["hotfix<br/>from hotfix/*"]
    end
    subgraph levels[Criticality]
        T["test"]
        LO["low"]
        M["medium"]
        HI["high"]
        CR["critical"]
    end
    C --> T
    C --> LO
    ST --> T & LO & M & HI & CR
    H --> T & LO & M & HI & CR
```


Releases come in three shapes: **candidates** (`1.4.0-rc.2`, cut on any branch other than `main` or `master`), **stable** (`1.4.0`, cut on `main` or `master`) and **hotfixes** (a release cut from a `hotfix/<code>` branch, which git-flow starts from `main`; the platform records it as `hotfix` even when its version is `-rc.N`). The default policy:

| Criticality | Candidates | Stable | Hotfix |
|---|---|---|---|
| `test` | yes | yes | yes |
| `low` | yes | yes | yes |
| `medium` | no | yes | yes |
| `high` | no | yes | yes |
| `critical` | no | yes | yes |

In words:

- **`test` accepts any release** — candidate, stable or hotfix.
- **A candidate is tried on `test` and `low`**; it never reaches `medium` or above.
- **A stable release serves any scope**, any version of it.
- **A hotfix goes anywhere**: production and every other level — that is what a hotfix is for.

The policy is this table, the same for every app; there is no setting that changes it.

## Where the rules run

```mermaid
sequenceDiagram
    participant U as User
    participant W as Web / MCP
    participant A as API gate
    participant R as Readiness
    participant K as Worker
    U->>W: deploy 1.4.0-rc.2 → prod-br (high)
    W->>A: POST apps/{id}/deploy {scope, version}
    A->>R: checks for (release, scope)
    R-->>A: scope.release-shape ✗ candidate at high
    A-->>W: 409 not deployable to prod-br
    U->>W: deploy 1.4.0 → prod-br
    W->>A: POST apps/{id}/deploy {scope, version}
    A->>R: checks for (release, scope)
    R-->>A: shape ✓ · aws.* ✓
    A->>K: job deploy (ctx.stage = "prod-br")
    K-->>W: run log · deployment row (release × scope)
```


The gate that refuses a deploy already exists — [readiness](concept_deployments.md#readiness) blocks a release the checks failed. Scope policy adds **static checks** to the same list, computed from what the platform already knows (the release row, the deployment rows, the scope):

| Check | Blocks when |
|---|---|
| `scope.release-shape` | a candidate aims at `medium`+; never for a stable release or a hotfix |

They show on the release page like every other check, per scope, and the deploy form refuses the same way (`409`, unless a maintainer, an admin or an owner sets `force` with a `reason`).

## Relationship with the stage

Underneath, the platform still says *stage*: a scope's name is the stage. The plugin receives `ctx.stage = scope.name`, so `aws/lambda` names stacks `<prefix>-<scope>`, and `ctx.criticality` carries the scope's criticality.

| Where | Holds |
|---|---|
| `scope` table | the app's scopes: `name`, `kind`, `criticality`, unique per app |
| `release.shape` | `candidate`, `stable` or `hotfix` |
| `release_readiness.stage`, `deployment.stage` | the scope's name |
| `POST apps/{id}/deploy` | takes `scope`, or `stage` (the same thing) |
| `[[deploy.targets]]` | unchanged: *where* and *who*; the scope says what it is and how much it matters |

A deploy of one scope at a time: a second deploy to a scope with one running is refused.

A release stays what it is: a tag on the repository, one row in `release`, cut with no scope in mind. The row carries a `shape`, set when the platform cuts it: `hotfix` when the branch is `hotfix/*`, `candidate` for a version with a pre-release part (`-rc.N`), `stable` otherwise. A release imported from the code host has no branch to read, so its shape comes from the version alone: an imported hotfix is `stable`.

## Kinds

The kind says what runs at the scope: `web`, `job`, `worker`, `static` or `library`. It is recorded, validated and shown (the scope table, the `deploy.stage` readiness check); it does not change how a deploy is verified or diagnosed yet.

A scope given no kind takes the default of the app's project type (`[project] type`): `web` for web and empty, `static` for static and docs, `worker` for worker, `job` for job and automation, `library` for library, plugin, cli, mobile and desktop — the last three ship release artifacts (binaries, installers, an EAS build) through the repository's own workflow. A type the platform does not know defaults to `web`; a templates repository sets another with `scope_kind` on its `types` row.

## Data model

```mermaid
erDiagram
    app ||--o{ scope : "has"
    app ||--o{ release : "cuts"
    release ||--o{ release_readiness : "checked for"
    scope {
        string name
        string kind "web job worker static library"
        string criticality "test low medium high critical"
    }
    release {
        string tag
        string version
        string shape "candidate stable hotfix"
    }
```

```
scope(id, app_id, name, kind, criticality, created_by, created_at)
      unique (app_id, name)
release.shape                  candidate | stable | hotfix
release_readiness              one row per (release, stage), stage = the scope's name
```

An app has no scopes until someone creates them.

## Creating scopes

Four ways, all producing the same name, kind and criticality (kind defaults to the [kind of the project type](#kinds), criticality to `low`):

- **Web**: the app's **Scopes** tab, **New scope**.
- **CLI**: `action-platform scopes create <name>` on the hosted platform (a dry run unless `--yes`).
- **MCP**: the `scopes_create` tool on the hosted platform.
- **`platform.toml`**: `[[scopes]]` for a repository that deploys on its own (below).

Editing a scope changes its kind and criticality, never its name; deleting it is refused while a deploy to it is running. Creating or deleting a scope and changing its criticality need `project.manage` (owner, admin, maintainer); changing its kind needs `app.release`.

## API

```
GET    projects/{p}/apps/{a}/scopes                      the app's scopes, the kinds and criticalities that exist, default_kind
POST   projects/{p}/apps/{a}/scopes                      {name, kind?, criticality}
PUT    projects/{p}/apps/{a}/scopes/{name}               {kind?, criticality}: no kind keeps the scope's
DELETE projects/{p}/apps/{a}/scopes/{name}               refused while a deploy to it is running
POST   apps/{id}/deploy {scope, version, dry_run, force}  stage is accepted as the same thing
GET    projects/{p}/apps/{a}/releases/{tag}/readiness    one row per scope
POST   projects/{p}/apps/{a}/releases/{tag}/readiness    {stage?}: queue the check for one scope, or every scope
```

## Web

- The app's **Scopes** tab: the table of scopes — name, kind, criticality, what each accepts — and **New scope** (Name, Kind — starting on the kind of the app's project type —, Criticality). A scope's menu edits or deletes it.
- **Deploy**: pick the release and the scope; the form refuses a release the scope does not accept and a blocked readiness unless *Deploy anyway* is ticked.
- **Releases**: the release page lists the verdict and the checks per scope.
- Criticality badge tones: `test` and `low` neutral, `medium` warning, `high` and `critical` danger.

## CLI and MCP

```
action-platform scopes list                               list the [[scopes]] of platform.toml
action-platform scopes list --app orders                  list the platform's scopes of an app
action-platform scopes get prod                           one scope as JSON
action-platform scopes create staging --criticality medium --yes
action-platform scopes update staging --criticality high --yes
action-platform scopes delete staging --yes
action-platform deployments create --scope prod-eu --version 1.4.0 --yes
action-platform releases readiness --scope prod-eu --version 1.4.0
```

`scopes list` and `scopes get` read the manifest, or the platform's scopes with `--app`. `scopes create`, `update` and `delete` change the platform's scopes only, are a dry run unless `--yes`, and never edit `platform.toml`; the name of a scope cannot change. `--scope` is the same option as `--stage`.

MCP, on a repository (reads `platform.toml`): `scopes_list`, `scopes_get`, `deployments_readiness`, `deployments_create`. On the hosted platform: `scopes_list`, `scopes_get`, `scopes_create`, `scopes_update`, `scopes_delete`, `releases_readiness`, `releases_recheck`, `deployments_create`.

`platform.toml` for a repository deploying on its own:

```toml
[[scopes]]
name = "dev"
kind = "web"
criticality = "test"

[[scopes]]
name = "prod"
kind = "web"
criticality = "high"
```

`[deploy]` keeps saying where and who; a repository without `[[scopes]]` releases but does not deploy.

## Decisions

- Scope belongs to the app, not the organization: two apps' `prod` are two different places.
- Criticality is on the scope, not on the release: a release does not know where it goes; the same `1.4.0` is harmless on `low` and a business risk on `critical`.
- The ladder (`test < low < medium < high < critical`) and the policy table are fixed.
- Rules run as readiness checks: one gate, one place the user reads why a deploy is refused.
- `stage` survives as the plugin's view of a scope (`ctx.stage = scope.name`): no plugin changes, and stacks keep their names.
- A scope carries no target, region, url or executor: those belong to the deploy configuration and the cloud. The scope says what runs there and how much it matters.

Related: [Deployments](concept_deployments.md) · [Releases](concept_releases.md)
