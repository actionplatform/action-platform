# MCP map

A visual map of the remote MCP server, generated from the tool catalog `capabilities` answers. Do not edit it by hand: `python -m action_platform.mcp.map` rewrites it and a test fails when it is stale. Search a tool by name with the browser's find, or read the same data as JSON with `python -m action_platform.mcp.map --json`.

## Domains

```mermaid
flowchart LR
    mcp(("MCP"))
    mcp --> orient["orient<br/>21 tools"]
    mcp --> organization["organization<br/>22 tools"]
    mcp --> apps["apps<br/>23 tools"]
    mcp --> git_flow["git_flow<br/>29 tools"]
    mcp --> release["release<br/>12 tools"]
    mcp --> deploy["deploy<br/>14 tools"]
    mcp --> ci["ci<br/>15 tools"]
    mcp --> access["access<br/>6 tools"]
    mcp --> security["security<br/>9 tools"]
    mcp --> hub["hub<br/>3 tools"]
    mcp --> live["live<br/>1 tools"]
    mcp --> secrets["secrets<br/>12 tools"]
    mcp --> observe["observe<br/>6 tools"]
```

## Flows

### Ship a change

```mermaid
flowchart LR
    branches_issue["branches_issue"] --> branches_start["branches_start"] --> branches_commit["branches_commit"] --> pull_requests_propose["pull_requests_propose"] --> pull_requests_open["pull_requests_open"] --> pull_requests_merge["pull_requests_merge"]
```

### Cut and deploy a release

```mermaid
flowchart LR
    releases_create["releases_create"] --> releases_readiness["releases_readiness"] --> deployments_create["deployments_create"] --> deployments_wait["deployments_wait"] --> apps_diagnose["apps_diagnose"]
```

### Undo a deploy

```mermaid
flowchart LR
    deployments_list["deployments_list"] --> deployments_rollback["deployments_rollback"] --> apps_diagnose["apps_diagnose"]
```

### Bring in an existing repository

```mermaid
flowchart LR
    projects_preview["projects_preview"] --> projects_plan["projects_plan"] --> apps_adopt["apps_adopt"]
```

### Publish and install a skill

```mermaid
flowchart LR
    hub_search["hub_search"] --> hub_publish["hub_publish"] --> hub_install["hub_install"]
```

### Keep a secret for an app

```mermaid
flowchart LR
    secrets_connections["secrets_connections"] --> services_secrets_create["services_secrets_create"] --> services_secrets_list["services_secrets_list"]
```

### Change or remove a secret

```mermaid
flowchart LR
    services_secrets_get["services_secrets_get"] --> services_secrets_update["services_secrets_update"] --> services_secrets_delete["services_secrets_delete"]
```

### Let an application read its secrets

```mermaid
flowchart LR
    services_secrets_tokens_list["services_secrets_tokens_list"] --> services_secrets_tokens_delete["services_secrets_tokens_delete"]
```

### Limit how long runtime tokens live

```mermaid
flowchart LR
    secrets_policy_get["secrets_policy_get"] --> secrets_policy_update["secrets_policy_update"]
```

### Understand a failing deploy

```mermaid
flowchart LR
    deployments_status["deployments_status"] --> deployments_logs["deployments_logs"] --> deployments_prompt["deployments_prompt"]
```

## Permissions

Tools per domain that need each permission the tool descriptions name.

| Domain | `app.configure` | `app.flow` | `app.release` | `app.sync` | `connect.manage` | `hub.publish` | `hub.read` | `org.manage` | `project.manage` | `secrets.audit` | `secrets.delete` | `secrets.token` | `secrets.view` | `secrets.write` | `settings.manage` | `team.manage` |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| orient | 5 |  |  |  |  |  |  | 3 |  |  |  |  |  |  |  |  |
| organization |  |  |  |  | 1 |  |  | 8 | 6 |  |  |  |  |  |  | 3 |
| apps | 3 |  | 4 | 1 |  |  |  |  | 8 |  |  |  |  |  |  |  |
| git_flow | 2 | 11 | 2 |  |  |  |  |  | 1 |  |  |  |  |  | 1 |  |
| release |  |  | 3 |  |  |  |  |  | 3 |  |  |  |  |  |  |  |
| deploy |  |  | 4 |  |  |  |  |  |  |  |  |  |  |  |  |  |
| ci |  | 3 | 1 |  | 1 |  |  |  |  |  |  |  |  |  |  |  |
| access |  |  |  |  |  |  |  | 6 |  |  |  |  |  |  |  |  |
| security |  | 1 |  | 1 |  |  |  | 5 |  |  |  |  |  |  |  |  |
| hub |  |  |  |  |  | 1 | 2 |  |  |  |  |  |  |  |  |  |
| secrets |  |  |  |  | 1 |  |  |  |  | 1 | 1 | 1 | 3 | 3 | 2 |  |

## Tools

### orient

Who you are, what is reachable, the local checkout, templates, written context and feedback to the platform's makers.

| Tool | Summary | Writes | Needs |
|---|---|---|---|
| `capabilities` | What this MCP server can do: its tools grouped by domain with a one-line summary and whether each writes, the usual flows, the concept pages (`docs`, each an... | no |  |
| `context_create` | Add a context entry to an app or a project; everyone who reads it sees it. Needs app.configure (developer or higher). Show the user the entry before calling. | yes | `app.configure` |
| `context_delete` | Delete a context entry; there is no history to bring it back. Needs app.configure and the maintainer role or higher. Ask first. | yes | `app.configure` |
| `context_discard` | Discard a proposed entry; it never reaches the app's context. Needs app.configure (developer or higher). Ask first. | yes | `app.configure` |
| `context_get` | One context entry of an app or a project, with its Markdown body. | no |  |
| `context_list` | The context entries people wrote about an app or a project (decisions, conventions, gotchas, who to ask), last changed first, with their full Markdown bodies... | no |  |
| `context_proposals` | The entries agent sessions proposed for an app from their closing summaries. None is in the app's context: show them to the user, who saves, edits or discard... | no |  |
| `context_save` | Save a proposed entry into the app's context, with the user's edits. Only on the user's explicit yes: a proposal never reaches the context without it. Needs... | yes | `app.configure` |
| `context_search` | The context entries of an app or a project whose title or body contains `query` (plain text, case-insensitive, no ranking). | no |  |
| `context_update` | Change the title, the body or the tags of a context entry; what is not given stays. The body is replaced as a whole. Needs app.configure (developer or higher). | yes | `app.configure` |
| `feedback_send` | Report feedback about Action Platform itself, to the people who build it: a bug in the platform, a platform tool that fails unexpectedly or refuses without a... | yes |  |
| `mcp_doctor` | Checks this MCP server: its version, how many tools it serves and how many are deprecated names, and, on the hosted server, that the platform answers and the... | no |  |
| `next_actions` | Where the app stands in the flow (issue, branch, pull request, release, readiness, deploy) and the tools to call next, each with a reason. Reads the checkout... | no |  |
| `organizations_candidates` | The organizations (GitHub), top-level groups (GitLab) or workspaces (Bitbucket) and the account the code host can read (needs org.manage). On GitHub, `instal... | no | `org.manage` |
| `organizations_import` | Import the picked repositories, teams and people of a GitHub organization, GitLab group or Bitbucket workspace (needs org.manage and an admin-scoped token).... | yes | `org.manage` |
| `organizations_leave` | Take the person this token acts as out of the organization: they lose every project and team here, and their tokens stop reaching it; their account stays. Th... | yes |  |
| `organizations_list` | Every organization the account belongs to, with the role there, the teams with the role in each, and what a token could be granted. The current token acts on... | no |  |
| `organizations_preview` | What importing would bring (needs org.manage): its repositories (imported_as when already an app), projects (GitHub Projects, GitLab subgroups, Bitbucket pro... | no | `org.manage` |
| `organizations_whoami` | Who these tools act as and what they may do: account, organization, organization role (owner, admin or member), `teams` with the role in each (maintainer, de... | no |  |
| `templates_list` | Project types, stacks, templates, clouds and services the platform can generate. | no |  |
| `templates_prompt` | The Markdown brief that makes any coding agent create an app from one template and take its first release to a scope: what the template is and generates (fro... | no |  |

### organization

Projects, teams, members, invitations and the plugin options of the organization.

| Tool | Summary | Writes | Needs |
|---|---|---|---|
| `members_invitations_create` | Invite a person into the organization (needs org.manage; only an owner invites an owner). A `member` joins the teams listed in `teams`, each with a role (mai... | yes | `org.manage` |
| `members_invitations_delete` | Cancel a pending invitation; its link stops working (needs org.manage). | yes | `org.manage` |
| `members_invitations_list` | Pending invitations into the organization: email, or the code-host login for one an import made without an email, organization role, the teams joined on acce... | no | `org.manage` |
| `members_list` | Members of the organization: organization role (owner, admin or member) and, for each team, the team role. | no |  |
| `members_remove` | Remove a person from the organization: they lose every project and team here; their account stays. Needs org.manage; only an owner removes an owner. Ask first. | yes | `org.manage` |
| `members_role` | Change a member's organization role: owner, admin or member (needs org.manage; only an owner gives or takes owner; the last owner cannot be demoted). A team... | yes | `org.manage` |
| `plugins_options_update` | Set plain options of a plugin of the organization, as Configure on its Connect card does (needs connect.manage); it checks the connection again. A secret opt... | yes | `connect.manage` |
| `projects_archive` | Archive a project with every app inside it, or reactivate it (needs project.manage). Archived, it leaves insights, delivery, risk and readiness totals, secur... | yes | `project.manage` |
| `projects_assign` | Give a project to a team, or take it away with team_id=null (needs project.manage). When the approval policy holds it, nothing changes yet: the answer is `ap... | yes | `project.manage` |
| `projects_create` | Create a project owned by a team (needs project.manage and an admin-scoped token): an owner or admin picks any team or none, a maintainer only a team they ma... | yes | `project.manage` |
| `projects_delete` | Delete a project and remove its apps from the platform. Repositories on the code host stay unless `repositories` is true. Needs project.manage. | yes | `project.manage` |
| `projects_list` | Projects with their team and apps; only the projects the account reaches (an admin sees every one, a member those of their teams); limited to the token's pro... | no |  |
| `projects_plan` | The plan of a finished install dry run of the project (needs project.manage), the newest unless `job` names one: per app its state (`missing`, `installed`, `... | no | `project.manage` |
| `projects_preview` | Run the project's install dry run (needs project.manage): on the worker, each app's repository is cloned fresh and the installer computes its plan — the file... | no | `project.manage` |
| `projects_prompt` | The Markdown brief to start work on a project: every app in your reach with its type, stack and repository, how they relate (shared deploy targets and scopes... | no |  |
| `teams_create` | Create a team in the organization (needs org.manage and an admin-scoped token). | yes | `org.manage` |
| `teams_delete` | Delete a team (needs org.manage and an admin-scoped token). Refused while the team still owns projects: the refusal names them, and projects_assign moves eac... | yes | `org.manage` |
| `teams_list` | Teams in the organization: each member with their team role, and the projects each team owns that the account reaches. | no |  |
| `teams_members_add` | Put an organization member on a team with a team role (needs team.manage: an owner, an admin or a maintainer of that team, and an admin-scoped token). A memb... | yes | `team.manage` |
| `teams_members_remove` | Take a member off a team; they stay in the organization and lose the team's projects (needs team.manage: an owner, an admin or a maintainer of that team). Wh... | yes | `team.manage` |
| `teams_members_update` | Change a member's role in a team: maintainer, deployer, developer or viewer (needs team.manage: an owner, an admin or a maintainer of that team, and an admin... | yes | `team.manage` |
| `teams_update` | Rename a team or change its description (needs org.manage and an admin-scoped token); an argument left out stays as it is. The change shows in the organizati... | yes | `org.manage` |

### apps

Apps: add, configure, clouds, services, health and code hosts.

| Tool | Summary | Writes | Needs |
|---|---|---|---|
| `apps_add` | Register a repository as an app inside a project on the platform. | yes | `project.manage` |
| `apps_adopt` | The Markdown brief that makes any coding agent review one app's install plan and install the platform locally with the CLI: files created and kept, warnings,... | no | `project.manage` |
| `apps_apply` | Commit an app's pending changes, a deploy target's overlay applied first when `overlay` names one, as a change run on the worker. | yes | `app.configure`, `app.release` |
| `apps_archive` | Archive one app, or reactivate it (needs project.manage). Archived, it leaves insights, delivery, risk and readiness totals, security counts and scans, sched... | yes | `project.manage` |
| `apps_change` | How a change run stands: `status` — queued, running, waiting_ci (nothing holds a worker), releasing, deploying, open (manual: the pull request awaits its mer... | no |  |
| `apps_cloud` | Apply a deploy overlay to the clone and set [deploy] target. Commit afterwards with branches_commit. The target serves every scope, so an app with a scope of... | yes | `app.release` |
| `apps_commits` | Recent commits: sha, subject, author, date. | no |  |
| `apps_configure` | Replace platform.toml: saved on the platform, then written into the clone as a pending change (mirrored=true) for branches_commit to commit. Validated as TOM... | yes | `app.configure`, `app.release` |
| `apps_context` | Recognise the local checkout the agent is working in: matches its git remote to an app on the platform and returns the app, its project, the organization and... | no |  |
| `apps_diagnose` | Health, status and URL of what is deployed. | no |  |
| `apps_get` | platform.toml as the platform keeps it, current branch, latest tag and whether the clone is clean; `omitted` names the tables of the repository's file this l... | no |  |
| `apps_init` | Generate a new app inside a project from a template: the repository is created on the code host attached to the organization and pushed right away — confirm... | yes | `project.manage` |
| `apps_list` | Apps the platform manages — one git repository each: id, name, url, branch, version. A token that spans every organization lists them all unless `organizatio... | no |  |
| `apps_manifest` | The app's platform.toml as the platform renders it (`content`), the repository's file as it is (`file`), and `omitted`: the tables of the file the rendering... | no |  |
| `apps_move` | Move one app (`id`) or several (`ids`) into another project of the same organization without losing anything. | yes | `project.manage` |
| `apps_prompt` | The Markdown brief that readies any coding agent to work on the app: repository, default and integration branches, language, type and template, scopes with t... | no |  |
| `apps_remove` | Remove an app from its project and drop the platform's clone. The repository on the code host stays unless `repository` is true. | yes | `project.manage` |
| `apps_suggest` | Ask the organization's AI provider (Settings, AI; refused while it is off) to read the app's existing CI (Jenkinsfile, .gitlab-ci.yml, .github/workflows, bit... | yes | `project.manage` |
| `apps_sync` | git fetch + fast-forward the platform's clone. Run before auditing or releasing. It runs on the platform's worker and is followed until it ends; one still ru... | yes | `app.sync` |
| `apps_tags` | The app's git tags, newest first; releases_list shows which are releases. | no |  |
| `list_hosts` | Code hosts connected to the organization (GitHub, GitLab, Bitbucket): id, kind, account and how it is authorised — never the token. | no |  |
| `services_add` | Add services/<name>/ to the clone. Commit afterwards with branches_commit. Needs app.configure; when the clone's [deploy] it saves adds, removes or edits a d... | yes | `app.configure`, `app.release` |
| `set_app_host` | Choose which connected code host, and so which token, the app's clone, pushes and pull requests use (needs project.manage) — the fix when a private repositor... | yes | `project.manage` |

### git_flow

Issues, branches, commits, pull requests, merge, branch protection, the agent sessions that do the work and the organization's events.

| Tool | Summary | Writes | Needs |
|---|---|---|---|
| `agent_sessions_close` | Close the session when the work ends; a hook closes the ones it opened, so call this for the sessions you opened with agent_sessions_create. Needs app.flow;... | yes | `app.flow` |
| `agent_sessions_create` | Open a session for this agent's work on an app, as the token's person; it starts `running`. Sessions are recorded on their own by the Claude Code hooks the C... | yes | `app.flow` |
| `agent_sessions_events` | A session's timeline, oldest first: the branches, commits, pushes, pull requests and issues made with its `session_id`, and the CI runs, test results and not... | no |  |
| `agent_sessions_get` | One agent session, with its summary once closed. | no |  |
| `agent_sessions_limit` | Change who sees the project's agent sessions. Needs project.manage (maintainer or higher). | yes | `project.manage` |
| `agent_sessions_list` | The agent sessions on an app, newest first: who runs which agent, on which issue and branch, and how each ended. Read the open ones before starting work so t... | no |  |
| `agent_sessions_record` | Record a CI run, a test result, a note, a milestone, a review, a decision or a blocker on an open session. Needs app.flow; only the person who opened it, or... | yes | `app.flow` |
| `agent_sessions_update` | Change an open session: its status, title, issue or branch; what is not given stays. Needs app.flow; only the person who opened it, or a maintainer, changes it. | yes | `app.flow` |
| `agent_sessions_visibility` | Who sees the agent sessions of the app's project: `project` (everyone who sees it), `maintainers` (only project.manage) or `owner` (the person who opened eac... | no |  |
| `branches_audit` | Check a branch and its commits against git-flow and Conventional Commits. Without `project` it audits the platform's clone of the app, which holds only what... | no |  |
| `branches_checkout` | Check the app out on another branch of its remote. Refuses while there are uncommitted changes. pull_requests_propose and pull_requests_open act on the branc... | yes | `app.flow` |
| `branches_commit` | Commit what apps_configure, apps_cloud or services_add changed in the clone. | yes | `app.configure` |
| `branches_issue` | Open an issue on the app's GitHub or GitLab repository with the platform's credentials; needs app.flow. Its `number` is the `code` branches_start takes. Conf... | yes | `app.flow` |
| `branches_list` | Remote branches, read from the code host, with their git-flow kind and any naming problem, the date of the last commit, the state of the branch's pull reques... | no |  |
| `branches_prompt` | The Markdown brief that makes any coding agent fix a branch that fails branches_audit: which branch name and which commits break which rule, how to rename th... | no |  |
| `branches_protect` | Apply the git-flow rules to the app's protected branches on the code host (needs app.configure): no direct push, force push or deletion, merges only through... | yes | `app.configure` |
| `branches_protection` | Whether the app's code host enforces git-flow: `enforce` (and whether the app or the organization default decides), and per rule — direct push, force push, d... | no |  |
| `branches_prune` | Delete the branches a merged pull request left behind: the pull request is merged and the branch tip is its head (or only platform bump commits). Never the d... | yes | `app.flow` |
| `branches_push` | Push the local checkout's current branch through the platform: for commits made on this machine, such as a regenerated lockfile. | yes | `app.flow` |
| `branches_start` | Start a git-flow branch on the app: right base, create <kind>/<code>[-slug], push it; the app is then checked out on it. A failure after the push still answe... | yes | `app.flow` |
| `branches_sync` | Bring the stable branch (main/master) back into develop; only that direction. | yes | `app.release` |
| `events_poll` | The recent events of the organization on what the token reaches, oldest first: agent sessions created, updated and closed, and pull request, CI run, deployme... | no |  |
| `protection_default` | Whether the organization enforces git-flow on the code host of every app that sets nothing of its own: `enforce` true means an app, new or imported, reports... | no |  |
| `pull_requests_fix` | Start Fix with AI for one app (needs app.flow, AI enabled with a key under Settings › AI; tokens count against the organization's monthly AI limit). The orga... | yes | `app.flow` |
| `pull_requests_merge` | Merge a pull request on the code host with the platform's credentials. | yes | `app.release` |
| `pull_requests_open` | Open the pull request from the clone's current branch on the code host with the platform's credentials. Confirm with the user first. Checked out on develop (... | yes | `app.flow` |
| `pull_requests_propose` | Compute the pull request for the clone's current branch: target, title, body, commits. Nothing is opened. | no |  |
| `pull_requests_status` | How a Fix with AI run stands: `mode` (ci or sandbox) and `status` — queued, running (the agent works, or an attempt in CI mode), waiting_ci (the draft pull r... | no |  |
| `set_protection_default` | Set the organization's default for git-flow enforcement on the code host (needs settings.manage). Turning it on queues the sweep that applies the rules to th... | yes | `settings.manage` |

### release

Versions, release notes, readiness and scopes.

| Tool | Summary | Writes | Needs |
|---|---|---|---|
| `releases_create` | Bump, changelog, tag and publish a release on the platform. | yes | `app.release` |
| `releases_get` | One release of the app: version, tag, sha, date, whether it is a pre-release and whether it is the latest. | no |  |
| `releases_list` | Releases known from tags: version, tag, sha, date, whether it is a pre-release. | no |  |
| `releases_notes` | Release notes for the app's users, written by the organization's AI provider from the release's conventional changelog, its commits since the previous tag, t... | yes | `app.release` |
| `releases_prompt` | The Markdown brief that makes any coding agent unblock a release: per scope the failed checks (and warnings) with id, detail and the fix the check reports, w... | no |  |
| `releases_readiness` | Whether a release can reach each scope, as the release page shows it: per scope a verdict (ok, blocked, pending) and the checks with id, severity, detail and... | no |  |
| `releases_recheck` | Run a new readiness check of a release on the worker (needs app.release): configuration, manifests, credentials, permissions and the destination's state, not... | yes | `app.release` |
| `scopes_create` | Create a scope for the app (needs project.manage). Show the user what will exist before calling. When the approval policy holds it, nothing changes yet: the... | yes | `project.manage` |
| `scopes_delete` | Delete a scope, so deployments_create no longer accepts it; refused while a deploy to it is running. Needs project.manage. Ask first. When the approval polic... | yes | `project.manage` |
| `scopes_get` | One scope of the app: its name, kind and criticality (test, low, medium, high, critical). | no |  |
| `scopes_list` | Where the app's releases are deployed: each scope with its kind and its criticality (test, low, medium, high, critical). Criticality decides what a scope tak... | no |  |
| `scopes_update` | Change a scope's criticality or kind; what is not given stays. Changing the criticality needs project.manage, the kind alone app.release. Raising the critica... | yes | `project.manage` |

### deploy

Deployments, rollbacks, approvals, freezes and recorded deliveries.

| Tool | Summary | Writes | Needs |
|---|---|---|---|
| `deployments_approvals` | The approval requests the caller may decide or made: a deploy, rollback, release, merge to the default branch, team membership change or app settings change... | no |  |
| `deployments_brief` | The Markdown brief that makes any coding agent roll one deploy target back in one scope: the release it runs, the earlier successful ones, the releases going... | no |  |
| `deployments_create` | Ship a release to one of the app's scopes. Defaults to preflight; call again with dry_run=false to deploy. Cut the release first (`releases_create`) when non... | yes | `app.release` |
| `deployments_decide` | Approve or reject an approval request as the caller. Only the people the policy resolved to decide; the requester (an agent session counts as the person who... | yes |  |
| `deployments_freezes` | The freeze windows the caller sees: organization-wide ones and those of the projects they reach, with the time zone `starts_at` and `ends_at` are read in. Wh... | no |  |
| `deployments_get` | One deployment of the app: target, scope, release, status, executor, who shipped it, where it can be seen and its error when it failed. Without `deployment`,... | no |  |
| `deployments_list` | The app's deploy targets — where releases go and who ships them — and what arrived at each, whoever executed it: the platform's worker, a workflow, a Jenkins... | no |  |
| `deployments_logs` | What the platform wrote while it ran a deployment, from line `after` on. `finished` false means more may come: call again with after=next until it is true. A... | no |  |
| `deployments_migrate` | Move a scope's AWS resources from the old name `ap-<org>-<project>-<app>` to the app's own prefix, without the project, as a rollout: every aws/lambda and aw... | yes | `app.release` |
| `deployments_prompt` | The Markdown brief that makes any coding agent fix one failed deployment: the error, the tail of the platform job's log, target, kind, stage, version and tag... | no |  |
| `deployments_record` | Record a deployment someone made outside the platform — a release that reached a target by hand or by a pipeline the platform does not observe. A deployment... | yes | `app.release` |
| `deployments_rollback` | Return one deploy target in one scope to an earlier release: a deploy of that existing tag to that target alone, so the other targets of the scope keep what... | yes | `app.release` |
| `deployments_status` | Where a deployment stands: queued, running, succeeded, failed or canceled, and `finished` once it is over. Answers at once: poll with it instead of deploymen... | no |  |
| `deployments_wait` | Wait until a deployment finishes, for at most `timeout` seconds (60 by default), and answer where it stands: `finished` false means it still runs, so call ag... | no |  |

### ci

Pipelines, runs, logs and CI servers.

| Tool | Summary | Writes | Needs |
|---|---|---|---|
| `add_ci_host` | Connect a CI server to the organization (needs connect.manage and an admin-scoped token). The token is read from `token_env` on this machine and sealed on th... | yes | `connect.manage` |
| `list_ci_hosts` | CI servers connected to the organization (never their tokens). | no |  |
| `pipelines_cancel` | Ask the app's CI to stop a run (needs app.flow). The CI server is resolved from the app; one that cannot stop runs refuses with the reason. The run ends when... | yes | `app.flow` |
| `pipelines_checks` | The checks of a branch, commit or pull request read live from the app's CI (GitHub Actions and the other checks of the commit): name, status, `elapsed_ms` fo... | no |  |
| `pipelines_get` | One CI run read live from the app's CI with the credentials the platform holds: status, stages, masked parameters, causes, changes, pending inputs and `waiti... | no |  |
| `pipelines_link` | The app's CI: `link` says which runner it reads (jenkins with ci_host_id and job, github_actions or gitlab_ci from the code host, none) and `runs` the latest... | no |  |
| `pipelines_list` | The pipelines of the app as the platform knows them from its CI (GitHub Actions workflows, GitLab CI, Jenkins jobs): name, kind and label. The CI server is r... | no |  |
| `pipelines_logs` | A CI run's log, read live from the app's CI with the credentials the platform holds: the Jenkins console, a GitHub Actions or GitLab CI job. Without `number`... | no |  |
| `pipelines_prompt` | The Markdown brief that makes any coding agent fix one failed CI run: runner, job, run number and link, ref and commit, the failed stages and tests, the tail... | no |  |
| `pipelines_queue` | The queue and executors of the CI server the app is linked to, read live with the credentials the platform holds; a job of an app outside your reach stays an... | no |  |
| `pipelines_retry` | Run a CI run again (needs app.flow; app.release when the job deploys or the run was not on a work branch or an open pull request's head). Whatever the pipeli... | yes | `app.flow` |
| `pipelines_run` | Start the app's linked pipeline on a branch or tag (needs app.flow; app.release when the job deploys or the ref is not a work branch or an open pull request'... | yes | `app.flow` |
| `pipelines_runs` | The app's runs read live from its CI, newest first: pipeline (`job`), number, status, branch, commit and who started it, with `errors` for a pipeline the CI... | no |  |
| `set_app_ci` | Point the app at the pipeline that already builds it, so pipelines_link and pipelines_run read and start it (needs app.release). | yes | `app.release` |
| `test_ci_host` | Reach a connected CI server with its stored token: ok, or the error it answered. | no |  |

### access

Who has access to the organization's services.

| Tool | Summary | Writes | Needs |
|---|---|---|---|
| `access_audit` | Drift per service: what each service holds against what the organization's members, roles and teams ask for — what a sync would change, members with no accou... | no | `org.manage` |
| `access_grant` | Give one person access on one service and record it in the mapping. Only that person's account is touched. Needs org.manage. | yes | `org.manage` |
| `access_offboard` | Remove a person everywhere: every grant of every linked account on every service, their entries in the mapping, and optionally their platform membership. The... | yes | `org.manage` |
| `access_revoke` | Take one grant away from one person and drop it from the mapping. Access that comes from the person's role or team stays; the answer says which. Needs org.ma... | yes | `org.manage` |
| `access_sync` | Make every service match the mapping. A service not imported yet is only imported — what it holds today goes into the mapping and nothing there is changed or... | yes | `org.manage` |
| `access_who` | Who has access to what. Give a person to see their accounts, live grants and drift on each service; give a service to list every account with access there. N... | no | `org.manage` |

### security

Vulnerabilities, scans, fix pull requests and repository settings.

| Tool | Summary | Writes | Needs |
|---|---|---|---|
| `security_branches` | Protection of each repository's default branch, from the host's branch rules: whether it is protected, required approving reviews, required status checks, wh... | no | `org.manage` |
| `security_configure` | Turn repository settings on or off across the organization's repositories (every one, or only `repo`). A dry run until `apply` is true: each repository's val... | yes | `org.manage` |
| `security_defaults` | The repository settings the organization writes on a repository when its app is added or imported; a setting that is null is left as the host has it. Needs o... | no | `org.manage` |
| `security_list` | Known vulnerabilities (OSV.dev) in the dependencies of every app of the project, on the default branch and in what each scope runs: counts by severity, how m... | no |  |
| `security_open` | Have the platform open the fix pull (merge) request for one app on its code host, any host the platform supports, no Dependabot: the vulnerable dependencies... | yes | `app.flow` |
| `security_prompt` | The Markdown brief that makes any coding agent fix the project's vulnerabilities: scope and counts, context, per-app repository and base branch, each vulnera... | no |  |
| `security_scan` | Scan every app of the project for vulnerabilities now (needs app.sync): the lockfiles are read from the code host's API, no clone. It waits for the scan and... | yes | `app.sync` |
| `security_settings` | Settings of each repository: visibility, default branch, archived, delete branch on merge, auto-merge, secret scanning, push protection, Dependabot alerts an... | no | `org.manage` |
| `security_standardize` | Replace the organization's default repository settings: a setting left out stops being written. It changes no repository that exists (security_configure does... | yes | `org.manage` |

### hub

Skills, plugins and assets the organization publishes: search, publish and install them.

| Tool | Summary | Writes | Needs |
|---|---|---|---|
| `hub_install` | Install a hub item on the machine this server runs on: a skill into its target's folder, a plugin through pip, an asset into `path` (needs hub.read). The def... | yes | `hub.read` |
| `hub_publish` | Lint a package with the rules the platform applies on upload and publish it as a new version of its hub item, creating the item the first time (needs hub.pub... | yes | `hub.publish` |
| `hub_search` | The hub items the caller reaches, each with its newest version, quality score and the targets it declares. Needs hub.read; items outside the caller's project... | no | `hub.read` |

### live

Whether the account may publish Action Studio's tasks and routines to Live, and which projects share.

| Tool | Summary | Writes | Needs |
|---|---|---|---|
| `live_status` | Whether the token may publish to Live (`can_publish`, which needs scope write) and the projects it reaches with `enabled`: whether each project shares its ta... | no |  |

### secrets

An app's secrets per scope, their access log, the runtime tokens an application reads them with and the organization's secret connections.

| Tool | Summary | Writes | Needs |
|---|---|---|---|
| `secrets_connections` | The organization's secret connections (the default first, with the state of its last test) and the secret backends the installed plugins provide. Needs conne... | no | `connect.manage` |
| `secrets_policy_get` | The organization's maximum runtime token lifetime in days; null when tokens live until revoked. Needs settings.manage. | no | `settings.manage` |
| `secrets_policy_update` | Cap the lifetime of the organization's runtime tokens: a token asked for longer is refused, one asked without expiry gets the cap. Tokens already issued keep... | yes | `settings.manage` |
| `services_secrets_create` | Register a new secret on one or several scopes through the organization's default connection; each scope ends `applied` or `failed` on its own. A name the ap... | yes | `secrets.write` |
| `services_secrets_delete` | Remove a secret's value from every scope, then the secret; a scope the backend refuses stays `failed` with the secret and the call answers 409, deleting agai... | yes | `secrets.delete` |
| `services_secrets_get` | One secret of the app: name, version, who changed it and when, and per scope `pending`, `applied` or `failed` with the error. Never a value. Needs secrets.view. | no | `secrets.view` |
| `services_secrets_list` | The app's secrets: name, version, who changed it and, per scope, `pending`, `applied` or `failed` with the error. Never a value. Needs secrets.view. | no | `secrets.view` |
| `services_secrets_log` | Every write to the app's secrets, newest first: who, which secret and scope, what (`created`, `updated`, `retried`, `deleted`) and how it ended. Needs secret... | no | `secrets.audit` |
| `services_secrets_retry` | Write a scope of a secret again after it failed. Needs secrets.write. | yes | `secrets.write` |
| `services_secrets_tokens_delete` | Revoke a runtime token for good: the application using it can no longer read secrets. Needs secrets.token. Ask the user first. | yes | `secrets.token` |
| `services_secrets_tokens_list` | The app's runtime tokens, newest first: name, scope, prefix, when and from which address last used (a token read from an unexpected address may have leaked:... | no | `secrets.view` |
| `services_secrets_update` | Write a new value to a secret as a new version, everywhere it is applied or on the `scopes` given. Needs secrets.write, and app.release for a scope of critic... | yes | `secrets.write` |

### observe

Logs, metrics, traces and alerts of a deployed app.

| Tool | Summary | Writes | Needs |
|---|---|---|---|
| `alerts_list` | The app's alerts in `scope`, per deploy target: name, state, reason, updated_at (epoch ms). `available` is false, with `detail`, when nothing reads this app'... | no |  |
| `logs_query` | The app's log lines in `scope` over the last `since` minutes, per deploy target, oldest first: timestamp (epoch ms), message, stream. `available` is false, w... | no |  |
| `logs_tail` | The newest log lines of the app in `scope`: those after `after`, else the last 15 minutes. Call again with the last timestamp returned to follow the log. `av... | no |  |
| `metrics_delivery` | The management dashboard over the projects the caller sees (owner/admin: every project; members: their teams' projects), for the last the last `since` agains... | no |  |
| `metrics_query` | The app's `metric` in `scope` over the last `since` minutes, one series per target: name, unit and points (timestamp in epoch ms, value), oldest first. `avai... | no |  |
| `traces_list` | The app's request traces in `scope` over the last `since` minutes, per deploy target: id, name, started_at (epoch ms), duration_ms, status. `available` is fa... | no |  |
