# Git-flow, enforced

One branch and commit model for every repository, checked by machines instead of reviewers.

Every project follows the same flow. Git hooks refuse the wrong move before it exists; CI refuses it on the pull request; the CLI and the MCP tools guide the right one.

```mermaid
gitGraph
    commit id: "chore: bootstrap"
    branch develop
    checkout develop
    commit id: "chore(release): 0.3.2-rc.1" tag: "v0.3.2-rc.1"
    branch feature/42-login
    checkout feature/42-login
    commit id: "feat(login): form"
    commit id: "test(login): cover form"
    checkout develop
    merge feature/42-login id: "PR #1 → develop"
    branch release/0.3.2
    checkout release/0.3.2
    commit id: "chore(release): 0.3.2-rc.2" tag: "v0.3.2-rc.2"
    checkout main
    merge release/0.3.2 id: "PR #2 → main"
    commit id: "chore(release): 0.3.2" tag: "v0.3.2"
    checkout develop
    merge main id: "back-merge"
    checkout main
    branch hotfix/PROJ-7
    checkout hotfix/PROJ-7
    commit id: "fix(auth): expiry"
    checkout main
    merge hotfix/PROJ-7 id: "PR #3 → main"
    commit id: "chore(release): 0.3.3" tag: "v0.3.3"
    checkout develop
    merge main id: "back-merge hotfix"
```

| Branch | Starts from | Merges into | Release |
|--------|-------------|-------------|---------|
| `feature/<code>`, `bugfix/…`, `chore/…`, `docs/…`, `refactor/…`, `test/…`, `ci/…`, `perf/…` | `develop` (or the default branch when there is no `develop`) | `develop` | `X.Y.Z-rc.N` pre-release |
| `release/<version>` | `develop` | `main` and `develop` | `X.Y.Z-rc.N` until merged |
| `hotfix/<code>` | `main` | `main` and `develop` | `X.Y.Z-rc.N` until merged |
| `support/<code>` | `main` | — (no pull request target) | `X.Y.Z-rc.N` |
| `develop` | — | `main` | `X.Y.Z-rc.N` pre-release |
| `chore/sync-<main>-<version or sha>` | `main` / `master` | `develop` only, with a merge commit | — |
| `main` / `master` | — | — | stable `X.Y.Z` → PyPI / npm / … |

Rules the hooks, CI and the code host apply: branch names are `<kind>/<code>[-slug]`; commits are [Conventional Commits](https://www.conventionalcommits.org/en/v1.0.0/); no direct commits on `main`, `master` or `develop` except `chore(release):`, `chore(platform):` and the bootstrap commit; a pull request may only target what the table allows.

What the audit (`action-platform gitflow audit`, the app's *Branch policy* card) looks at: on a work branch, the commits since it left `develop`/`main`; on `main`, `master` or `develop`, the commits after the last tag — and once `platform.toml` is in the history, only those on the path down from the commit that added it. A repository imported with years of commits in another style is not asked to rewrite them, and merged pull requests are not "direct commits". The hooks, not the audit, are what stop a commit landing on a protected branch.

```bash
action-platform branches start feature 42 login   # develop → pull → feature/42-login → push
action-platform gitflow audit                     # audit branch + commits
action-platform pull-requests open                # target and body from the rules and the commits
action-platform pull-requests open                # run again: the audit, then the new commits pushed to the pull request already open
action-platform releases create patch --yes       # rc off main/master, stable on them; a dry run without --yes
```

## Keeping develop in sync

A `release/…` or `hotfix/…` branch merged into `main` must also reach `develop`; otherwise the next release cut from `develop` undoes it. The branch that brings it back is `chore/sync-<main>-<version or sha>` (`chore/sync-master-0.69.0`), cut from the stable branch: the rules let it target `develop` and nothing else (no target at all in a repository without `develop`), it is always merged with a merge commit whatever `[gitflow.merge]` says, and its git-flow check looks only at the commits it adds to the stable branch.

What counts as missing: the commits of `main`/`master` whose change `develop` does not hold. Nothing is missing when merging the stable branch into `develop` would leave `develop`'s files as they are; otherwise a commit is missing when it is not on `develop` and no commit of `develop` carries the same patch (`git patch-id`), so a hotfix squashed or cherry-picked into `develop` counts as there. Merge commits and commits without content (an empty `chore(release):`) are never listed.

- The audit (`action-platform gitflow audit`, `branches_audit`) prints `develop behind <main>: N commit(s)` with their subjects, from the last fetch; it does not fail on it.
- A release from any branch but `main`, `master` or `support/*` is refused while that branch lacks a commit of the stable branch, and the refusal lists them (up to 20): `action-platform releases create` compares against `origin/<main>` after fetching it; the hosted platform (the app's Release action, the `releases_create` MCP tool, its dry run included) answers on a blobless clone when the code host's compare lists anything, and the compare alone (merge commits left out) when that clone fails. When a back-merge pull request is already open, the refusal names it.
- On the hosted platform the *Branch policy* card and `branches_audit` show `develop behind <main>: N commits` the same way, refreshed with the app's snapshot.
- A release readiness check of a pre-release (`X.Y.Z-rc.N`) adds `synced`: a warning, never a block, listing the commits the host's compare shows on the stable branch and not at the tag — deploying it would undo them on that scope.
- A release readiness check of a stable tag adds `synced` too: a warning, never a block, when the stable branch has commits past the tag (a promotion merged after it was cut), listing them and pointing to a new patch release from the stable branch.
- A stable release on `main`/`master` (`action-platform releases create`, the `releases_create` MCP tool, the app's Release action, dry runs included) is refused while another promotion pull request into that branch is open — head `develop`, `release/*` or `hotfix/*`, the release's own `release/<version>` left out — naming each one: merged after the tag, it would move the stable branch past it. Merge or close it first. A host that does not list pull requests, or fails to, skips this check.

### Promoting develop to the stable branch

An rc release on `develop` stays on `develop`. A stable version of what `develop` holds is a pull request from `develop` into `main`/`master`, merged with a merge commit, followed by a stable release there. Through the remote MCP tools:

1. `branches_checkout` with `branch=develop`: the pull request tools act on the branch the platform's clone is on;
2. `pull_requests_propose` and `pull_requests_open` with `base=master` (or `main`): git-flow lets `develop` target only the stable branch;
3. `pull_requests_merge` with its number, a dry run first, then `dry_run=false`;
4. `releases_create` with `branch=master`, a dry run first, then `dry_run=false`.

A release of a commit that already carries a tag of its series is refused with `409`, the code `already_released` and a `next_step` naming the calls to make instead: on `develop`, the promotion above; on the stable branch with `develop` ahead, the same; elsewhere, a pull request into the branch first. The `next_step` is in the error payload (`detail.next_step`) and at the end of its text. A successful rc release from `develop` answers the promotion as its `next_step`; a stable release answers that it queued the back-merge.

The back-merge into `develop` is queued by the merge into the stable branch and by the stable release, never by an rc release.

### Automatic back-merge

On the hosted platform, when the platform merges a pull request into `main`/`master` (`pull_requests_merge`, `action-platform pull-requests merge`) or cuts a stable release there, and the repository has a `develop` branch, it queues a `back_merge` job:

1. it skips when `develop` already holds every change of the stable branch, or when a back-merge of the app is still open (that one is checked again instead);
2. it starts `chore/sync-<main>-<ref>` at the stable branch's head — `<ref>` is the released version, or the first 7 characters of the merge commit — and opens a pull request from it into `develop` listing the missing commits;
3. in `auto` mode the platform merges it once the merge plan passes — CI green on its head (or no check needed with `ci = "none"`), the reviews `develop` requires, git-flow — with a merge commit. No job waits for CI: the scheduled sweep checks it every 2 minutes while CI runs, and a CI or pull request webhook delivered for the app checks it at once; a pull request with no check reported after 15 minutes, or still running after 6 hours, is not merged.

It stays open and *pending*, with the reason on the app page (`back-merge pending: <reason> · PR #N`), when:

- merging the stable branch into `develop` conflicts: the files are listed; merge it into the sync branch by hand and push — once its head moves, the platform checks it again;
- a gate fails (CI failed, a review is missing, the code host refused the merge);
- the organization's mode is `manual` (Settings, `PUT /api/v1/settings/back-merge` with `{"mode": "manual"}`; `auto` is the default): the platform only opens the pull request.

A pending back-merge is checked again every 10 minutes; once it is merged or closed on the code host the platform records that and stops. On Bitbucket, where the platform does not start branches, the job fails saying so: merge the stable branch into `develop` on the code host.

Sync develop does the same on demand (`POST /api/v1/projects/{project}/apps/{app}/sync-develop`, `app.release`): a dry run (the default) answers the stable branch, the commits the host's compare shows on it and not on `develop` (merge commits left out) and the branch it would open; `{"dry_run": false}` queues the job. `GET …/back-merge` answers the app's latest back-merge.

## Pushing commits made on your machine

`branches_commit` commits only what the platform's tools changed. A change made in the local checkout — a lockfile regenerated by the package manager, a patched source file — reaches the code host with `action-platform branches push` or the `branches_push` MCP tool:

```bash
action-platform branches push package.json package-lock.json -m "fix(deps): bump lodash to 4.17.21"
action-platform branches push --pr --body "Fixes GHSA-…"   # also open the pull request, or update the open one
```

The named files are committed (staged by name, the message checked as a Conventional Commit, refused on a protected branch), the branch passes the git-flow audit, and then:

- logged in to a platform (`action-platform login`), the commits origin does not have travel as a git bundle to the app's `push` route; the platform audits them again in a temporary clone and pushes with its own credentials for the code host (see below) as a `push` job (`app.flow`, the `write` scope), listed with its author under the app's jobs — the remote `branches_push` tool does the same from the checkout it is pointed at;
- otherwise, or with `--local`, git pushes with this machine's credentials (the local `branches_push` tool), and no job records it.

Either way the push is a fast-forward: a branch that diverged from origin is refused, never forced. For vulnerable dependencies the platform can also do the whole fix itself: `security_open` queues a `security_fix` job that bumps them, relocks with the package manager in a temporary clone and opens the pull request.

## Merging a pull request

`pull_requests_merge` (remote MCP) and `action-platform pull-requests merge <number> [--app id|name] [--merge|--yes]` merge a pull request through the hosted platform, with its credentials for the code host. On github.com, when the organization's GitHub App is installed on the repository with *Contents* and *Pull requests: Read and write*, those credentials are an installation token of that app for every branch, push, commit, pull request, merge, tag and release the platform writes (`branches_start`, `branches_push`, `branches_commit`, `pull_requests_open`, `pull_requests_merge`, `releases_create`, change runs, fix and back-merge pull requests), so GitHub shows the app as the actor; otherwise, and on GitLab and Bitbucket, they are the app's code host connection. Both are dry runs until asked (`dry_run=false`, `--merge`): the dry run lists what blocks the merge and the method it would use. `merge --yes` runs the dry run and, only when nothing blocks, the merge in the same call; it skips no gate, approval or freeze, and a blocked pull request is not merged. Each reason is concrete: on GitHub a CI gate names the checks that are queued or running, with how long each has waited when GitHub gives a start time, or the checks that failed; a branch that does not merge cleanly says so; and when GitHub reports the pull request as blocked and no gate explains it, the plan says the host gives no cause instead of naming one. GitLab and Bitbucket report only the pipeline's state, so their reasons stay at that level. A merge needs `app.release` in the caller's role and the `release` scope on the token, like a release, and runs as a `merge` job on the worker, so it is listed with its author under the app's jobs.

It merges only when every gate passes:

- the pull request is open and not a draft;
- CI is green on its head commit — a pending, failed or missing check blocks it;
- the reviews the base branch requires are in, and no reviewer requested changes;
- git-flow holds: the head is a git-flow branch, the base is a target the table above allows, and every commit the base does not have is a Conventional Commit.

The method comes from the branch kind: `merge` for promotions (`release/…`, `hotfix/…`, `develop`), `squash` for every other kind. `[gitflow.merge]` in the app's configuration overrides it per kind with `merge`, `squash` or `rebase`:

```toml
[gitflow.merge]
feature = "rebase"
bugfix = "rebase"
```

The merge is pinned to the head commit its gates checked: a push in between makes the code host refuse it. GitHub and GitLab merge (GitLab takes `merge` or `squash`; it rebases with the project's own merge method); on Bitbucket the platform refuses and the pull request is merged on the code host.

## No AI references

Commit messages and pull request text never mention AI or AI tools: no Claude, Claude Code, Codex, Gemini, ChatGPT, Copilot, no `Co-Authored-By` trailer for an AI, no "Generated with", no "AI-assisted" badge. The commit-msg hook, `action-platform gitflow audit` (on every commit body between the branch and its base), the hosted `gitflow` check and the merge gate fail with `commit message mentions AI or an AI tool`; opening a pull request refuses a title or body that does. `branches_rules` lists the rule.

## Kinds

`feature bugfix hotfix release support chore docs refactor test ci perf` — branch names are `<kind>/<code>[-slug]`; `<code>` is the issue or ticket (`42`, `PROJ-7`, `0.3.2` for a release). On the hosted platform, `branches_issue` (remote MCP) and `action-platform branches issue "title"` open the issue on the app's GitHub or GitLab repository and answer its number; the platform records it, with who asked, among the app's jobs.

## Where the rules live

One implementation, four enforcers:

| Where | What |
|---|---|
| the code host (`[gitflow.protection]`) | GitHub, GitLab or Bitbucket itself refuses a direct push, a force push and a deletion on `main`, `master` and `develop`, creating, pushing to, force-pushing and deleting a `release/**` branch except as the GitHub App (GitHub), and a merge whose checks did not pass — see below |
| the git hooks (`action-platform install`) | `pre-commit` refuses a branch name that is not git-flow; `commit-msg` refuses a non-conventional subject or a direct commit on a protected branch; `pre-push` refuses pushing a branch with a wrong name, or a protected branch with non-release commits |
| [ci-scripts](https://github.com/actionplatform/ci-scripts) `gitflow.sh` | the same checks on every pull request, from GitHub Actions, GitLab CI or Jenkins |
| the library | the rules as Python for the CLI, the MCP tools and the web app's audit |

Each hook is a short POSIX `sh` script that runs `python -m action_platform hook <name>` with the Python the platform was installed with, so the checks are the library's. Git runs it with its own `sh` — the one in [Git for Windows](https://gitforwindows.org/) on Windows — and no bash is needed. Running `install` again rewrites the hooks for the Python it runs on; do that after moving or reinstalling the CLI.

Hooks you already had are kept: an existing `pre-commit`, `commit-msg` or `pre-push` that is not ours is renamed to `<name>.pre-action-platform` and still runs after the platform's check. When `core.hooksPath` points at an unversioned directory the hooks go there instead of `.git/hooks`; when it points at a versioned one (Husky's `.husky/`, lefthook) nothing is touched and git-flow is enforced by CI only — the CLI says so.

Commits allowed on protected branches: `chore(release): …`, `chore(platform): …` and `chore: bootstrap …`. Merge and revert commits are exempt from the Conventional Commit check, not from this rule. The platform's commit endpoint (`branches_commit`) is stricter: it refuses every commit on a protected branch, `chore(platform):` included, unless the request sets `direct`, which needs `app.release`; otherwise the changes go on a new branch with a pull request.

## Enforced on the code host

The hooks can be skipped (`--no-verify`) and a check only advises until the host requires it. With `[gitflow.protection] enforce = true` the platform sets the rules on the code host itself, through the host's API, with the app's connection:

```toml
[gitflow.protection]
enforce = true
branches = ["main", "develop"]   # optional; default: whichever of main, master and develop the repository has
```

| Rule | GitHub | GitLab | Bitbucket Cloud |
|---|---|---|---|
| Direct push blocked, pull request required | ruleset `pull_request` rule | Premium: protected branch, push allowed to the platform's account only. Free: **not active** — Free cannot exempt one account, Maintainers keep push access | branch restriction `push`, the platform's account the only exception |
| Force push blocked | ruleset `non_fast_forward` | protected branch, `allow_force_push = false` | branch restriction `force` |
| Deletion blocked | ruleset `deletion` | protected branch (Maintainers can still delete one from the UI or API) | branch restriction `delete` |
| Required checks | ruleset `required_status_checks`: `gitflow`, `conventional-commit` and the app's CI contexts | "Pipelines must succeed" (the pipeline runs the `gitflow` and `conventional-commit` jobs) | `require_passing_builds_to_merge` + `enforce_merge_checks`: a count of passing builds, never a name; blocking only on Premium, which the platform cannot read, so it shows as check-based |
| Branch names `<kind>/<code>[-slug]` | Enterprise: ruleset `branch_name_pattern`; otherwise the required `gitflow` check | Premium: push rule `branch_name_regex`; otherwise the `gitflow` job | the `gitflow` step |
| Conventional Commits | Enterprise: ruleset `commit_message_pattern`; otherwise the required `conventional-commit` check | Premium: push rule `commit_message_regex`; otherwise the `conventional-commit` job | the `conventional-commit` step |
| Release branches | ruleset `action-platform git-flow releases` on `release/**`: `creation`, `update`, `deletion`, `non_fast_forward`, the GitHub App the only bypass actor | **not active** | **not active** |
| Branch deletion (every branch) | **not active**, see below | **not active** | **not active** |

**Release branches and branch deletion.** On GitHub a second ruleset, `action-platform git-flow releases`, covers every `release/**` branch with `creation`, `update`, `deletion` and `non_fast_forward`, the GitHub App its only bypass actor: only the platform creates a `release/<version>` branch, pushes its release commit and deletes it after the merge. A person's token, a local `git push` and the app's code host connection are refused on `release/**`, so a release needs the GitHub App installed on the repository with *Contents* and *Pull requests* write; a local `action-platform releases create --yes` on a project not linked to a platform cannot create the branch once the ruleset is applied.

`hotfix/*` stays open, and no ruleset blocks deleting other branches, because a ruleset can exempt only the GitHub App and the flows that create and delete those branches act as a person:

- people push their fixes to `hotfix/*` and, after rewording commits, force-push them (`git push --force-with-lease`);
- GitHub's *Automatically delete head branches* stops deleting a branch a ruleset protects, and the git-flow fix for a misnamed branch deletes the old name with `git push origin --delete`.

`branches_protection` lists them as `release_branches` (native when the ruleset is active, covers `release/**`, has the four rules and exempts only the GitHub App; anything else is drift) and `branch_deletion` (inactive, with this reason). `main`, `master` and `develop` keep their own deletion block. GitLab and Bitbucket report both as inactive: the platform sets them only on GitHub.

**Long-lived branches without a deletion block.** When the `deletion` rule does not hold `main`, `master` and `develop` — a private repository on GitHub Free, which cannot have rulesets, a missing ruleset or one that leaves a branch out — *Automatically delete head branches* would delete `develop` the moment a `develop` → `main` pull request is merged, on GitHub or through the platform. Applying protection then turns `delete_branch_on_merge` off on the repository, the one guard such a plan allows, and lists it under `changes`; `branches_protection` reports the combination as drift naming that fix until it is applied. Where the rule is active the setting is left alone, so feature branches keep being deleted on merge. A merge run by the platform (`pull_requests_merge`) whose head is `main`, `master` or `develop` checks the same on the head itself: when GitHub would delete it and nothing protects it, the dry run says so and the merge turns `delete_branch_on_merge` off before merging; a head the host deleted anyway is recreated at the merged commit.

Each rule is reported as **native** (the host refuses it), **check** (a required CI check refuses it) or **inactive**, with the reason — a plan that lacks the feature, a permission the connection does not have, a check the repository's CI does not run. The platform never shows a rule as enforced when the host did not accept it.

**Required checks** are the ones the repository's CI really reports: `gitflow` and `conventional-commit` when the CI files on the protected branch declare jobs (GitHub Actions job name, GitLab CI job, Bitbucket step) by those names — the [templates](https://github.com/actionplatform/templates) ship them — plus, for an app whose CI is a Jenkins server, the status contexts that server reported on the last merged pull requests (`jenkins/ci`, say), plus the names listed in `[gitflow.protection] checks`. A detected check that never reports is never required: it would block every merge. A name in `checks` is required as written, so list only a context every pull request receives. Reading the contexts a server reported needs *Commit statuses: Read* on the GitHub App; without it, name them in `checks`.

**Who may still push.** Only the platform's own identity, so `chore(release)` commits still land:

- GitHub: the organization's GitHub App — the one *Create GitHub App* made under Connect → Git — as the ruleset's only bypass actor (`actor_type: Integration`, the app's id). The rulesets are read and applied with an installation token of that app for the repository's owner. The app needs *Administration: Read and write* (rulesets) on an installation that reaches the repository. A release never relies on the bypass: on a protected branch it goes through a pull request that the host merges once its checks pass ([releases](concept_releases.md#what-a-release-does)). Nothing is applied, and the status names the reason with the action that fixes it, when the organization has no GitHub App connection (*Create the GitHub App*), the platform does not hold the app's private key — an app set up before the platform kept the key created from the manifest, or one entered with *I already have one* (*Create the GitHub App again*), the app is not installed on the repository's owner (*Install*), or the installation lacks a permission (*Review the app's permissions*: accept the new permissions on the installation; if the app does not request them, add them under its *Permissions & events* first).
- GitLab (Premium) and Bitbucket: the account behind the app's connection (`GET /user`). Connect with an account that is the platform's — a bot user, a group or project access token on GitLab — not a person's: whoever that account is keeps push access.

Nobody else bypasses, owners and admins included.

**New apps** created on the platform get `enforce = true`. **Every other app** — added, imported or adopted — follows the organization's default, which is on until the organization turns it off (Settings → Git rules, `PUT /api/v1/settings/protection`): adding or importing an app queues its `protection` job right away, and the hourly sweep keeps every enforced app in step. An app opts out with `[gitflow.protection] enforce = false` or in its Settings › Git (Branch protection). A repository whose host refuses rules (archived, private on GitHub Free) reports them *Not active* with the reason; the sweep and the import go on. A deploy never turns it on.

**Drift.** Every hour the worker reads the host of each enforced app; when the rules differ (a bypass actor added, a rule removed, a branch unprotected) it puts them back and writes an event in the app's Activity with what changed and, when the host says, who. Turning enforcement off stops that; what the host has stays until it is removed there. Turning it on takes `app.configure`; turning it off takes `project.manage` (a maintainer, an admin or an owner), and the app's Activity records who did it.

Related: [Development standards](usecase_standards.md) · [Releases](concept_releases.md) · [platform.toml](concept_manifest.md) · [CLI › Git-flow](use_cli.md#git-flow)
