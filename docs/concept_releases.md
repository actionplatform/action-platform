# Releases

A release is a version of a repository, or of one component of it: a tag, a changelog entry and a release on the code host. It is what a deploy ships. This page covers how a release is cut; where it goes is in [scopes](concept_scopes.md) and [deployments](concept_deployments.md).

## Overview

- The version lives in `LAST_VERSION` and follows semantic versioning.
- On `main` or `master`, a release is stable: `X.Y.Z`. On any other branch, it is a candidate: `X.Y.Z-rc.N`.
- The changelog is generated from the Conventional Commits since the last tag.
- One command does the rest: write the files, commit, tag, push, publish on the host.

```mermaid
flowchart LR
    R["release [level] [--component name]"] --> V{branch?}
    V -->|main / master| S["X.Y.Z"]
    V -->|other| RC["X.Y.Z-rc.N"]
    S & RC --> T["LAST_VERSION · CHANGELOG.md<br/>commit · tag · push · host release"]
```

## Getting started

```bash
action-platform release --dry-run      # the next version and its changelog
action-platform release minor          # patch (default), minor, major, or an exact X.Y.Z
action-platform release --rc           # force a candidate on main
```

In the web app: the app's **Releases** tab, **New release**. Over MCP: the `release` tool, a dry run by default.

## Components

A repository that ships several artifacts declares components in `platform.toml`. Each has its own path, `LAST_VERSION`, `CHANGELOG.md` and tag prefix:

```toml
[components.web]
path = "apps/web"

[components.api]
path = "apps/api/app"
```

| Parameter | Type | Required | Default | Description |
|---|---|---|---|---|
| `[components.<name>]` | table | no | — | one component; `<name>` is its tag prefix (`<name>/vX.Y.Z`) |
| `path` | string | no | the component's name | directory holding its `LAST_VERSION` and `CHANGELOG.md`; only commits that touch it enter its changelog |

`action-platform release --component api patch` cuts `api/vX.Y.Z`. Without `--component`, the release is the repository itself (`vX.Y.Z`), and its changelog excludes every component path. This repository uses three components; [Development › Releasing this repository](contribute_development.md#releasing-this-repository) shows them.

### This repository's release chain

Pushing an `api/vX.Y.Z` or `web/vX.Y.Z` tag starts `.github/workflows/release-chain.yml`:

1. builds and pushes the component's images through `docker-publish-images.yml`;
2. on each Dokploy platform (GitHub environments `cloud` and `stackin`), pins the new images in the compose service, deploys it and waits for it to finish;
3. checks health: the API answers `401`, the web app `200`;
4. on a failed deploy or health check, redeploys the previous images and fails the run, so the failure shows on the tag.

Release candidates (`-rc.N`) build images only. A deploy target that declares `component` ships only that component's tags, and one without ships only root tags, so a `web/v*` release deployed to `web-production` runs `web-images` alone.

The tag must be pushed by a person or a GitHub App: a tag pushed with the workflow's own `GITHUB_TOKEN` starts no workflow.

Set these secrets on each environment (`cloud`, `stackin`), never in the repository:

```bash
gh api -X PUT repos/<owner>/<repo>/environments/cloud
gh secret set DOKPLOY_API_KEY --env cloud
gh secret set DOKPLOY_HOST --env cloud
gh secret set DOKPLOY_COMPOSE_ID --env cloud
gh secret set API_HEALTH_URL --env cloud
gh secret set WEB_HEALTH_URL --env cloud
```

| Secret | Value |
|---|---|
| `DOKPLOY_API_KEY` | API key of the Dokploy panel (Settings › Profile › API) |
| `DOKPLOY_HOST` | panel host name, without `https://` |
| `DOKPLOY_COMPOSE_ID` | id of the compose service running the platform |
| `API_HEALTH_URL` | an API URL that answers `401` without a token |
| `WEB_HEALTH_URL` | the web app URL, answering `200` |

Repeat with `--env stackin`. The image build keeps using the repository secrets `DOCKERHUB_USERNAME`, `DOCKERHUB_TOKEN` and `SENTRY_AUTH_TOKEN`.

## What a release does

1. Refuses a dirty tree, a version that already exists, a tag that exists locally or on `origin`.
2. Computes the next version from `<path>/LAST_VERSION`, or from `0.0.0` when the component has never been tagged. On a branch other than `main`/`master` (or with `--rc`) it is `X.Y.Z-rc.N`, counting only that component's tags; `--stable` forces a stable version.
3. Renders the changelog from Conventional Commits since the component's last tag, limited to commits that touched `path`; the root excludes every component path.
4. Writes `LAST_VERSION`, prepends `CHANGELOG.md`, syncs `package.json` / `pyproject.toml` / `__version__` under `path`.
5. Commits `chore(release): [<name> ]X.Y.Z`.
   - **On a branch git-flow protects** (`main`, `master`, `develop`), nothing is pushed to that branch:
     1. The release first reads the branch's rules on the host and refuses with the reason when they ask for something the platform cannot give alone: approving reviews, a code owner review, the merge queue.
     2. It commits on `release/X.Y.Z` (`release/<name>-X.Y.Z` for a component) and pushes that branch.
     3. It opens a pull request into the base and checks it against the gates `merge_pull_request` uses: open, not a draft, CI green on its head, no missing or requested-changes reviews, git-flow on its branches and commits. While CI runs it waits, for up to an hour. A pull request on which no check reports is merged after about two minutes.
     4. The host merges the pull request with the method git-flow gives a `release/*` branch: `merge` by default, or what `[gitflow.merge] release` names.
     5. The release tags the merge commit, pushes the tag, publishes the release on the source host and only then deletes `release/X.Y.Z`. A host that refuses the deletion is asked twice more, two seconds apart; when the branch still stays, the release is merged, tagged and published all the same, and the result carries the reason in `warnings` (the CLI prints it, the job result and the MCP answer include it) so the branch can be deleted by hand.

     A rerun of the same release, such as a job the worker restarts while it waits, may find `release/X.Y.Z` already on the remote. If that branch holds the bump just planned (the same `LAST_VERSION` and version files, and a `CHANGELOG.md` that names the version), the rerun continues from it and opens or reuses the pull request. A branch holding anything else is refused, and nothing is written.

     A read the host answers with 502, 503 or 504 is asked again twice, after one and after three seconds, before the release gives up; a write (a push, a pull request, a merge, a tag) is never repeated, since the host may have applied it, and a rerun continues from what it left.

     Any other failed gate stops the release before anything is tagged. A merge the host refuses (a conflict) also stops it. A host that cannot merge through its API (Bitbucket) is refused on these branches.
   - **On any other branch**, the release commits on the branch, tags, pushes both and publishes the release (pre-release when rc). A refused push (the branch moved on the remote meanwhile) deletes the tag and the commit again, so nothing half-published stays in the workspace.

   Neither path needs a bypass of the branch's rules.
6. When a CI server (Jenkins) is connected to the app, starts its job with the new version as the `version` parameter, waits for it, and fails with `CI <name> failed` when the build fails.

In the web app the release card offers a **Component** field when `platform.toml` declares components — the repository itself or one of them, each with its own current version, tag prefix (`api/v…`) and changelog; the releases list badges every component release with its name and marks the latest of each. The CLI takes `--component`, the API and the remote MCP `release` tool `component`.

The hosted API cuts a release without the app's clone. On GitHub and GitLab it reads the branch's head and tags from the remote, the commits since the last tag from the host's compare API, and commits the bumped files, opens and merges the pull request and makes the tag and the release through the host's API, following step 5 above. On Bitbucket, for an app without host credentials, and for a repository with components, it clones the branch into a temporary folder, runs the steps above there and deletes the folder after. On github.com, when the organization's GitHub App is installed on the repository with *Contents* and *Pull requests: Read and write*, every branch, commit, pull request, merge, tag and release a hosted release writes is written with an installation token of that app, so GitHub shows the app, not a person, as the actor; otherwise, and on GitLab and Bitbucket, with the app's code host connection. The web form and the API also take a release **name** and Markdown **notes**, which go above the generated changelog in `CHANGELOG.md` and on the host.

`--dry-run` stops after step 3 and prints the version, the changelog and the steps the release would take. The API and both MCP `release` tools return those steps as `steps`, and the pull request's URL as `pull_request`. A hosted release runs as a job: the remote MCP tool follows it for 15 minutes, then answers with its job id for `job_status` and `job_logs`.

## Deploys ship releases

A deploy names a version — `action-platform deploy --version X.Y.Z`, the `version` field of `POST /api/v1/apps/{id}/deploy`, the release picked in the web — or takes the tag HEAD sits on; anything else is refused. The tag is checked out for the build and the deploy, so what runs in the cloud is always a commit the release process produced, reproducible from the tag alone.

One deploy at a time per scope: a deploy to a scope where another one is queued or running is queued behind it and starts when it finishes; another scope goes ahead. On the platform a deploy never carries a cloud key: the worker signs a token about the app and the target exchanges it for credentials — see [identity](concept_identity.md).

## Readiness

A release carries, per scope, whether it can be deployed there: checked by the worker right after the release is cut, again on request, and stored on the release. Configuration, manifests, credentials, permissions and the destination's state are looked at; nothing is built. A blocked release is refused by the deploy unless forced. The checks, the levels and the gate are in [deployments › readiness](concept_deployments.md#readiness).

## The release table

The platform keeps one row per tag of an app in `release`, whoever named it first: `platform` when the release was cut here, the code host (`github`, `gitlab`, `bitbucket`, or any other importer) when it published one, `git` when the tag simply exists in the clone. The three merge by tag — a host or the platform enriches what git alone knew (name, notes, url, author), git never overrides a host — so a tag always has a row, on GitHub or on a plain git server. Each row carries its `component` and `version` (`web/v1.2.3` → `web`, `1.2.3`), and every [deployment](concept_deployments.md) references the row of the release it shipped.

## Limitations

- Versions are semantic (`[release] strategy = "semver"`) and changelogs come from Conventional Commits (`changelog = "conventional"`); commits in another format are left out of the changelog.
- A release publishes nothing to a registry or a cloud by itself. Publishing is a deployment of the release to a scope.

## Related

[Git-flow](concept_git_flow.md) · [Scopes](concept_scopes.md) · [Deployments](concept_deployments.md) · [platform.toml](concept_manifest.md)
