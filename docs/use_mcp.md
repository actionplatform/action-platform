# MCP

The platform ships as an MCP server. Claude Code, Codex, Cursor — anything that speaks MCP — gets 28 local tools, plus the tools of installed plugins (`templates_list`, `projects_init`, `projects_install`, `branches_start`, `branches_audit`, `pull_requests_propose`, `releases_create`, `scopes_list`, `scopes_get`, `deployments_readiness`, `deployments_create`, `apps_diagnose`, …) or 128 remote ones (projects and their apps, configuration and change runs, git-flow and back-merge, releases and their notes, readiness, deployments, jobs, CI, security and Fix with AI, the management insights, importing a GitHub organization, GitLab group or Bitbucket workspace, plus orientation, organization management, access on the organization's services and read-only checks of its GitHub repositories), prompts that put them in the right order (local: `new_service`, `ship_feature`, `cut_release`, `deploy_project`, `adopt_repository`, `fix_gitflow`; remote: `orient`, `new_app`, `ship_change`, `cut_release`, `deploy_app`, `adopt_repository`, `adopt_organization`) and, from the plugin repository, 17 skills that make the agent preview and ask before anything leaves the machine. Every tool carries an input schema and an output schema (`action_platform/mcp/schemas.py`), and a platform error — a refused permission, an unknown app, a git-flow violation — comes back as the tool's error text, so the agent can read why.

```bash
pipx install action-platform
action-platform mcp                 # stdio
action-platform mcp --http          # http://127.0.0.1:8765/mcp
```

Claude Code — the plugin, its 17 skills and the Codex/Cursor manifests live in [actionplatform/action-platform-mcp](https://github.com/actionplatform/action-platform-mcp):

```bash
/plugin marketplace add actionplatform/action-platform-mcp
/plugin install action-platform@action-platform
```

Any client — add to `.mcp.json`:

```json
{ "mcpServers": { "action-platform": { "command": "uvx", "args": ["--from", "action-platform", "action-platform-mcp"] } } }
```

## Loading the server

A client reads its MCP configuration when a session starts. A server added to `.mcp.json` or to the client's settings, a plugin installed afterwards and a changed `command` or `env` reach the tools only in a new session: close the client and open it again. Nothing is wrong with the configuration when the tools are missing until then.

Check what the client sees, with the name `claude mcp list` prints:

```bash
claude mcp get <name>      # scope, command, and whether the client reached the server
```

`Status: ✓ Connected` means the server started and answered. A failure names the command that did not start; run that command by hand to see why (the plugin repository's README covers the launcher). Inside a session `/mcp` lists the servers and reconnects one that failed.

The server does not send `notifications/tools/list_changed`: it assembles its tools once, when it starts, and never changes them afterwards, so there is nothing to announce. Tools of a plugin installed with `action-platform plugin install` appear after the server restarts, which a new session does.

## Local vs remote

```mermaid
flowchart LR
    subgraph local["action-platform mcp"]
        L1[MCP tools] --> C1[[core]] --> F[(files in cwd)]
    end
    subgraph remote["action-platform mcp --remote"]
        L2[MCP tools] -->|Bearer| V["/api/v1/* (gate: role ∩ scope ∩ reach)"] --> API[action-platform-api serve] --> WS[(workspaces)]
    end
    login["action-platform login <url>"] -.->|device flow · scoped JWT| L2
```

| | `action-platform mcp` | `action-platform mcp --remote` |
|---|---|---|
| Acts on | the current directory and files on this machine | apps on the hosted platform you logged in to |
| Tools | `templates_list`, `projects_init`, `projects_install`, `projects_push`, `apps_cloud`, `services_add`, `projects_get`, `branches_start`, `branches_worktrees_remove`, `branches_audit`, `projects_hooks`, `pull_requests_propose`, `pull_requests_open`, `branches_push`, `releases_create`, `scopes_list`, `scopes_get`, `deployments_readiness`, `deployments_create`, `deployments_rollback`, `apps_diagnose`, `deployments_record`, `branches_rules`, `pipelines_runs`, `pipelines_get`, `pipelines_logs`, `pipelines_queue`; plugin tools such as `aws_lambda_stacks`, `aws_lambda_functions`, `dokploy_projects`, `dokploy_applications`, `dokploy_deployments` | `organizations_whoami`, `apps_context`, `organizations_list`, `projects_list`, `projects_prompt`, `teams_list`, `members_list`, `projects_create`, `projects_delete`, `teams_create`, `teams_members_add`, `teams_members_remove`, `projects_assign`, `members_role`, `members_remove`, `organizations_leave`, `members_invitations_list`, `members_invitations_create`, `members_invitations_delete`, `apps_list`, `apps_add`, `apps_init`, `apps_remove`, `apps_move`, `apps_sync`, `apps_get`, `apps_prompt`, `branches_audit`, `branches_prompt`, `apps_commits`, `branches_list`, `branches_prune`, `apps_tags`, `releases_list`, `releases_get`, `branches_start`, `branches_checkout`, `pull_requests_propose`, `pull_requests_open`, `pull_requests_merge`, `branches_sync`, `branches_issue`, `branches_push`, `apps_manifest`, `apps_configure`, `apps_cloud`, `services_add`, `branches_commit`, `releases_create`, `releases_notes`, `deployments_create`, `deployments_rollback`, `apps_diagnose`, `deployments_list`, `deployments_get`, `deployments_status`, `deployments_logs`, `deployments_wait`, `deployments_record`, `deployments_prompt`, `deployments_brief`, `deployments_migrate`, `scopes_list`, `scopes_get`, `context_list`, `context_search`, `context_get`, `context_create`, `context_update`, `context_delete`, `scopes_create`, `scopes_update`, `scopes_delete`, `releases_readiness`, `releases_prompt`, `releases_recheck`, `pipelines_link`, `pipelines_checks`, `pipelines_list`, `pipelines_runs`, `pipelines_get`, `pipelines_queue`, `pipelines_logs`, `pipelines_prompt`, `set_app_ci`, `pipelines_run`, `list_ci_hosts`, `add_ci_host`, `test_ci_host`, `list_hosts`, `set_app_host`, `projects_preview`, `projects_plan`, `apps_adopt`, `organizations_candidates`, `organizations_preview`, `organizations_import`, `templates_list`, `templates_prompt`, `branches_rules`, `access_audit`, `access_who`, `access_grant`, `access_revoke`, `access_offboard`, `access_sync`, `security_branches`, `security_settings`, `security_configure`, `security_defaults`, `security_standardize`, `branches_protection`, `branches_protect`, `security_list`, `security_scan`, `security_prompt`, `security_open`, `metrics_delivery`, `insights`, `logs_query`, `logs_tail`, `traces_list`, `alerts_list`, `pull_requests_fix`, `pull_requests_status`, `apps_apply`, `apps_change` |
| Templates | official repository, or another one with `source=url[@ref]` | official plus every repository the organization added under Templates; custom entries are addressed by `source=<name>` |
| Permissions | whatever your user can do | your organization role (`owner`, `admin`, `member`) and, for a member, your role in the team that owns each project (`maintainer`, `deployer`, `developer`, `viewer`; a project outside your teams does not exist for you) narrowed by the token's scope (`read`, `write`, `releases_create`, `admin`) and reach (one organization or all, optionally one project or app); a refused call names the missing permission or scope |
| Credentials | your environment | the JWT from `action-platform login` (everything your role allows by default; `--scope read` for a read-only assistant, `--scope read,write,release` for one that ships but cannot manage the organization), sent as `Authorization: Bearer` to `/api/v1/*` (the web app forwards the path to the API, whose gate applies the rules); the server also sends the MCP client's name (`clientInfo`) so *Connected apps* can show Claude Code, Codex or Cursor next to the token |

The local server also registers the tools of the enabled plugins, named `<slug>_<name>` (for example `dokploy_projects`, `aws_lambda_stacks`); they are not core tools, and the remote server has none.

### Tools both servers serve

A tool both servers serve keeps its name and the meaning of every parameter they share: same name, type, default and description on both. The local variant acts on a checkout on this machine (`project`, default the cwd) and needs no login; the remote variant acts on an app of the platform (`id` from `apps_list`) with the account's role and the token's scope. Work on the files of this machine with the local server; read or change what the platform holds (the clone, CI, releases, deployments) with the remote one. `capabilities` lists each shared tool with what its local and remote variant take under `variants`, and a test fails when a shared tool diverges from this table.

<!-- variants:start -->
| Tool | Local takes | Hosted takes | Differs |
|---|---|---|---|
| `apps_cloud` | `project`, `cloud` | `id`, `target` | `source`: a url[@ref] locally, the name of a repository from templates_list on the platform |
| `apps_diagnose` | `project` | `id` | - |
| `branches_audit` | `since` | `id` | - |
| `branches_push` | - | `id`, `pull_request`, `title`, `body`, `draft`, `session_id` | - |
| `branches_rules` | - | - | - |
| `branches_start` | `project`, `push`, `from_ref`, `worktree` | `id`, `session_id` | - |
| `capabilities` | - | - | - |
| `deployments_create` | `project` | `id`, `background` | - |
| `deployments_record` | `project`, `app`, `failed` | `id`, `ok` | - |
| `deployments_rollback` | `project`, `to_version` | `id`, `dry_run`, `background` | `target`: optional locally (every target), required on the platform; `stage`: optional locally (from the branch), required on the platform |
| `feedback_send` | - | - | - |
| `mcp_doctor` | - | - | - |
| `next_actions` | `project` | `id` | - |
| `pipelines_get` | `pipeline` | `id`, `job` | - |
| `pipelines_logs` | `pipeline` | `id`, `job` | `number`: required locally, on the platform null reads the latest failed run |
| `pipelines_queue` | - | `id` | - |
| `pipelines_runs` | - | `id`, `status` | `pipeline`: required locally (the pipeline to read), on the platform a filter |
| `pull_requests_open` | `project` | `id`, `session_id` | - |
| `pull_requests_propose` | `project` | `id` | - |
| `releases_create` | `project` | `id`, `branch` | - |
| `scopes_get` | `project` | `id` | - |
| `scopes_list` | `project` | `id` | - |
| `services_add` | `project`, `service` | `id`, `name` | `source`: a url[@ref] locally, the name of a repository from templates_list on the platform; `provider`: locally the providers this machine's templates list, on the platform any of docker, aws-rds, aws |
| `templates_list` | `source` | - | - |
<!-- variants:end -->

`deployments_list` answers with the app's targets, `summary` (per target and scope, the newest deployment and `live_version`, the release that last shipped there) and the latest `limit` deployments (10 by default, 200 at most), filtered by `stage` and `target` when given, whoever shipped them (`sync=true` asks the observed pipelines first; the worker also asks them every minute while one of their deployments is queued or running, and `stale: true` marks one still queued or running past its target's `stale_after` minutes, 60 by default); on the remote server `apps_sync`, `releases_create` and `deployments_create` (when not a dry run) always run on the worker, like the web: the tool follows the run until it ends and answers with its result, or with its `status` when it still runs after fifteen minutes, and `deployments_create` with `background=true` answers `queued` at once (a dispatched Jenkins target records each scope the build covers); `deployments_status`, `deployments_logs` and `deployments_wait` follow a deployment; `releases_readiness` returns the checks the release page shows per scope — a `blocked` verdict makes `deployments_create` refuse that scope — `releases_prompt` (`id`, `tag`, optional `scope`) answers the Markdown brief that makes any coding agent fix the failed checks — each with its detail and the fix it reports, the tools that apply it and how to re-run readiness — and `releases_recheck` runs a new check, waits for it and answers the readiness; `deployments_record` writes down a delivery made outside the platform — a release, always. `deployments_brief` (`target`, `stage`) answers the Markdown brief that makes any coding agent roll one target back in one scope: what runs, the earlier successful releases, what going back undoes, the migrations between them where the code host lists them, the risks, and the steps through `deployments_rollback`. `deployments_rollback` (`id`, `target`, `stage`, optional `version`) puts an earlier release back on that one target in that scope — the other targets of the scope keep what they run — through the deploy path: `app.release` and a `releases_create`-scoped token, readiness and criticality gates, a job on the worker, recorded and audited like a deploy; without `version` it takes the release the target ran successfully before the current one, and it is a dry run until called with `dry_run=false`. `deployments_prompt` (`deployment`, an id from `deployments_list`) answers the Markdown brief the Deployments screen's Copy prompt gives for a failed deployment: error, masked log tails of the platform job and of the CI run's failed stage, readiness, the last successful deploy and the steps to diagnose, fix on a branch, release and redeploy. Both default `releases_create` and `deployments_create` to dry runs; the tool descriptions tell the agent to show the result and ask before calling again with `dry_run=false`. `releases_create` accepts `branch`: stable versions come only from `main`/`master`, any other branch yields `X.Y.Z-rc.N`. `releases_create` also accepts `component`: one of the app's `platform.toml` components, tagged `<component>/vX.Y.Z`; without it the repository is released. `deployments_get`, `deployments_status`, `deployments_logs` and `deployments_wait` (`id`, optional `deployment`, an id from `deployments_list`; without it the app's latest deployment) read one deployment without naming the job behind it: `deployments_get` answers its row, `deployments_status` where it stands (`queued`, `running`, `succeeded`, `failed` or `canceled`, and `finished`), `deployments_logs` (`after=next` until `finished`) what the platform wrote while it ran it, and `deployments_wait` (`timeout` seconds, at most 900, default 300) waits for it to finish and answers as it stands when the time passes (`finished` false means it still runs). A deployment made outside the platform has no log. There is no MCP tool that tears a deployment down: that stays on the CLI (`action-platform deployments destroy`).

On the local server `branches_start` also takes `from_ref` (create the branch from `<base>` or `origin/<base>` without checking the base out) and `worktree` (`true` or a path: create the branch in a new git worktree and leave the current checkout as it is; `true` puts it at `<checkout>/.worktrees/<kind>-<code>` and refuses when git does not ignore `.worktrees/`); its answer carries `worktree`, the path or null. Pass that path as `project` to `branches_audit`, `branches_push` and `pull_requests_open`; once the pull request is merged, `branches_worktrees_remove` (`worktree`, `project`) removes it, refusing one with uncommitted changes, and leaves the branch.

On the remote server `branches_start` is idempotent: the same kind and code answers the branch that is already on the host, `pushed: true`, instead of failing. When the branch was created and pushed but the platform could not record it or refresh its snapshot, the answer is still the branch, with `warning` saying what failed; an error before the push leaves nothing behind.

On the remote server the app's pending edits (what `apps_cloud`, `services_add` and `apps_configure` wrote and no commit took yet) never block `branches_start`: the branch starts from the latest base and the edits stay pending on it, for `branches_commit`. An edit to a file the branch changed since it was made is merged into the new version, never written over it; when both changed the same lines the tool refuses with the files named: discard the edits (**Discard changes** on the app's Settings › Deploy) and apply the change again.

On the remote server `releases_list` answers the app's releases, `releases_get` one of them by version (`1.4.0` means `v1.4.0`) or tag, and `releases_notes` the AI release notes of a tag: a dry run unless `dry_run=false`, which writes them on the code host's release (a run still going answers with its `status`, and its `job_id` goes back in `job` to write those notes). `releases_create` is a dry run unless `dry_run=false`, locally and remotely. The readiness tool of the local server is `deployments_readiness`; the remote one is `releases_readiness`.

On the local server `scopes_list` and `scopes_get` read `[[scopes]]` of `platform.toml`, and `deployments_readiness` runs the same checks as `action-platform readiness` for a release and a scope (configuration, manifests, credentials, permissions, the destination's state; nothing built or changed) and answers with a `verdict` and every check's id, severity, detail and fix, so the agent sees a blocked release before the dry run. `releases_create`, `deployments_create` and `deployments_rollback` obey the platform on a [linked project](use_cli.md#on-a-linked-project) (the CLI is logged in and the checkout's git remote is an app there): the platform runs them, dry runs included, and nothing runs on this machine; a freeze refuses (code `frozen`), a held action answers with `approval` and `message` (`waiting for approval: <id>`), `deployments_create` and `deployments_rollback` take `reason` (a hotfix during a freeze needs one, and it opens an approval request), `deployments_rollback` takes `target` and, without `version`, deploys the release that target ran in `stage` before the current one, and a platform that cannot be reached refuses. A remote that is an app of one of your organizations the token does not reach refuses too, and nothing runs on this machine (see [the rule](use_cli.md#on-a-linked-project)). An unlinked project runs them locally, with no platform rules. The local server has no tool that tears a target down; `action-platform destroy` obeys the same rule. `deployments_record` reaches the platform the CLI is logged in to (`action-platform login`): a delivery made outside it, for the app whose name the checkout's `platform.toml` carries unless `app` says otherwise. The `cloud` and `service` parameters of `projects_init`, `apps_cloud` and `services_add` list what this machine's templates and enabled plugins offer (a plugin's cloud such as `dokploy` included); `templates_list` describes each.

`projects_init` takes `owner` (default: the account of this machine's host credentials), `author` (default `git config user.name`), `license` (`mit`, `apache-2.0` or `none`, the default — no `LICENSE`) and `host`, and answers which owner, author and licence it used. `projects_push` creates a private repository unless `private=false`, and refuses a project whose `platform.toml` names no owner. `apps_init` on the remote server takes `license` and `private` (default true) the same way; the author is the organization's commit identity when it set one.

Apps live in projects: `apps_add` and `apps_init` take a `project` (id or slug from `projects_list`) and answer with `registry_id`, the id every other app tool takes; `apps_remove` and `projects_delete` leave the repositories on the code host unless `repository` / `repositories` is true — irreversible, so the rules below make the agent ask first. `apps_remove` is a dry run unless `dry_run` is false: it lists what goes with the app (N scopes, N deployments, readiness checks, vulnerability scans, jobs and logs, the CI link, the code host, protection settings, adoption state, pending edits) and warns, when the repository has no `platform.toml`, that *this app can't be registered again without installing the platform on the repository*.

`apps_move(project, id | ids, dry_run)` moves one app or several (all or none) into another project of the same organization (`project` is its id or slug). Only the project changes: the app id, `registry_id`, scopes, deployments, releases, readiness, jobs and logs, vulnerability scans, CI link, code host, protection, adoption state and pending edits stay; nothing is cloned and `platform.toml` is not checked. A dry run by default, it shows each app's project before and after (`moved` false for one already there); `dry_run=false` moves. It needs `project.manage` on the source and the target — an owner or admin anywhere, a maintainer only between projects of teams they maintain — refuses a project in another organization with the reason, and is recorded in the app's activity. New in 0.56.0.

## Tool names

Tools are named `<resource>_<verb>`: `organizations`, `projects`, `teams`, `members`, `apps`, `branches`, `pull_requests`, `access`, `security`, `templates`, `releases`, `deployments`, `pipelines` and `scopes`. Git-flow, Fix with AI and adoption sit under the resource they act on, with a verb for a name (`branches_audit`, `pull_requests_fix`, `apps_adopt`). Every earlier name stays registered and callable as a deprecated alias of the same operation, but `tools/list` leaves it out so each operation shows once (`capabilities` with `include_deprecated` lists them): its description starts with `Deprecated:` and names the new tool, and a prompt or a brief of the platform names only the new ones. Aliases are removed in a later minor release, announced in the changelog.

| Deprecated | Use |
|---|---|
| `insights` (remote server) | `metrics_delivery` |
| `list_scopes` | `scopes_list` |
| `create_scope` (remote server) | `scopes_create` |
| `update_scope` (remote server) | `scopes_update` |
| `delete_scope` (remote server) | `scopes_delete` |
| `release` | `releases_create` |
| `app_releases` (remote server) | `releases_list` |
| `release_notes` (remote server) | `releases_notes` |
| `release_readiness` (remote server) | `releases_readiness` |
| `deploy` | `deployments_create` |
| `list_deployments` (remote server) | `deployments_list` |
| `rollback` | `deployments_rollback` |
| `record_deployment` | `deployments_record` |
| `readiness` (local server) | `deployments_readiness` |
| `ci_runs` (local server) | `pipelines_runs` |
| `ci_run` (local server) | `pipelines_get` |
| `get_ci_run` (remote server) | `pipelines_get` |
| `ci_log` (local server) | `pipelines_logs` |
| `get_ci_run_log` (remote server) | `pipelines_logs` |
| `ci_queue` (local server) | `pipelines_queue` |
| `get_ci_queue` (remote server) | `pipelines_queue` |
| `run_ci` (remote server) | `pipelines_run` |
| `get_ci_checks` (remote server) | `pipelines_checks` |
| `whoami` (remote server) | `organizations_whoami` |
| `list_organizations` (remote server) | `organizations_list` |
| `leave_organization` (remote server) | `organizations_leave` |
| `import_organization` (remote server) | `organizations_import` |
| `preview_organization_import` (remote server) | `organizations_preview` |
| `list_import_organizations` (remote server) | `organizations_candidates` |
| `list_projects` (remote server) | `projects_list` |
| `create_project` (remote server) | `projects_create` |
| `delete_project` (remote server) | `projects_delete` |
| `project_context_prompt` (remote server) | `projects_prompt` |
| `assign_project_team` (remote server) | `projects_assign` |
| `preview_install` (remote server) | `projects_preview` |
| `install_plan` (remote server) | `projects_plan` |
| `init_project` (local server) | `projects_init` |
| `push_project` (local server) | `projects_push` |
| `install_platform` (local server) | `projects_install` |
| `project_info` (local server) | `projects_get` |
| `install_hooks` (local server) | `projects_hooks` |
| `list_teams` (remote server) | `teams_list` |
| `create_team` (remote server) | `teams_create` |
| `add_team_member` (remote server) | `teams_members_add` |
| `teams_add` (remote server) | `teams_members_add` |
| `remove_team_member` (remote server) | `teams_members_remove` |
| `teams_remove` (remote server) | `teams_members_remove` |
| `set_team_member_role` (remote server) | `teams_members_update` |
| `teams_role` (remote server) | `teams_members_update` |
| `list_members` (remote server) | `members_list` |
| `set_member_role` (remote server) | `members_role` |
| `remove_member` (remote server) | `members_remove` |
| `list_invitations` (remote server) | `members_invitations_list` |
| `members_invitations` (remote server) | `members_invitations_list` |
| `invite_member` (remote server) | `members_invitations_create` |
| `members_invite` (remote server) | `members_invitations_create` |
| `cancel_invitation` (remote server) | `members_invitations_delete` |
| `members_cancel` (remote server) | `members_invitations_delete` |
| `list_apps` (remote server) | `apps_list` |
| `add_app` (remote server) | `apps_add` |
| `remove_app` (remote server) | `apps_remove` |
| `move_app` (remote server) | `apps_move` |
| `sync_app` (remote server) | `apps_sync` |
| `app_info` (remote server) | `apps_get` |
| `app_context_prompt` (remote server) | `apps_prompt` |
| `init_app` (remote server) | `apps_init` |
| `current_context` (remote server) | `apps_context` |
| `app_commits` (remote server) | `apps_commits` |
| `app_tags` (remote server) | `apps_tags` |
| `read_manifest` (remote server) | `apps_manifest` |
| `write_manifest` (remote server) | `apps_configure` |
| `set_cloud` (remote server) | `apps_cloud` |
| `cloud_set` (local server) | `apps_cloud` |
| `apps_service` | `services_add` |
| `add_service` (remote server) | `services_add` |
| `service_add` (local server) | `services_add` |
| `diagnose` | `apps_diagnose` |
| `apply_overlay` (remote server) | `apps_apply` |
| `change_run` (remote server) | `apps_change` |
| `adoption_prompt` (remote server) | `apps_adopt` |
| `suggest_adoption` (remote server) | `apps_suggest` |
| `app_branches` (remote server) | `branches_list` |
| `start_branch` | `branches_start` |
| `checkout_branch` (remote server) | `branches_checkout` |
| `push_branch` | `branches_push` |
| `sync_develop` (remote server) | `branches_sync` |
| `commit_changes` (remote server) | `branches_commit` |
| `create_issue` (remote server) | `branches_issue` |
| `gitflow_audit` | `branches_audit` |
| `gitflow_rules` (local server) | `branches_rules` |
| `gitflow_fix_prompt` (remote server) | `branches_prompt` |
| `branches_fix` (remote server) | `branches_prompt` |
| `protection_status` (remote server) | `branches_protection` |
| `apply_protection` (remote server) | `branches_protect` |
| `propose_pull_request` | `pull_requests_propose` |
| `open_pull_request` | `pull_requests_open` |
| `merge_pull_request` (remote server) | `pull_requests_merge` |
| `fix_with_ai` (remote server) | `pull_requests_fix` |
| `ai_fix_run` (remote server) | `pull_requests_status` |
| `migrate_name` (remote server) | `deployments_migrate` |
| `list_freezes` (remote server) | `deployments_freezes` |
| `list_approvals` (remote server) | `deployments_approvals` |
| `decide_approval` (remote server) | `deployments_decide` |
| `deploy_fix_prompt` (remote server) | `deployments_prompt` |
| `deployments_fix` (remote server) | `deployments_prompt` |
| `rollback_prompt` (remote server) | `deployments_brief` |
| `readiness_fix_prompt` (remote server) | `releases_prompt` |
| `releases_fix` (remote server) | `releases_prompt` |
| `recheck_readiness` (remote server) | `releases_recheck` |
| `ci_fix_prompt` (remote server) | `pipelines_prompt` |
| `pipelines_fix` (remote server) | `pipelines_prompt` |
| `get_app_ci` (remote server) | `pipelines_link` |
| `project_security` (remote server) | `security_list` |
| `scan_project_security` (remote server) | `security_scan` |
| `security_fix_prompt` (remote server) | `security_prompt` |
| `security_fix` (remote server) | `security_prompt` |
| `open_security_fix_pr` (remote server) | `security_open` |
| `branch_protection` (remote server) | `security_branches` |
| `github_branch_protection` (remote server) | `security_branches` |
| `repo_settings` (remote server) | `security_settings` |
| `github_repo_settings` (remote server) | `security_settings` |
| `set_repo_settings` (remote server) | `security_configure` |
| `repo_settings_default` (remote server) | `security_defaults` |
| `set_repo_settings_default` (remote server) | `security_standardize` |
| `list_matrix` | `templates_list` |
| `template_prompt` (remote server) | `templates_prompt` |
| `secrets_tokens` (remote server) | `services_secrets_tokens_list` |
| `secrets_revoke` (remote server) | `services_secrets_tokens_delete` |
| `secrets_policy` (remote server) | `secrets_policy_get` |
| `secrets_cap` (remote server) | `secrets_policy_update` |

The pipelines tools resolve the CI server themselves: from the app on the remote server, and on the local server from the only CI server plugin installed or set up on the machine; the new names take no `kind`, while the deprecated `ci_*` tools of the local server keep it. `pipelines_runs`, `pipelines_get`, `pipelines_logs`, `pipelines_queue` and `pipelines_checks` read; `pipelines_run` (remote server) starts the app's pipeline on a ref, and whatever it does runs, so ask first. `pipelines_cancel` (`id`, `number`, optional `job`; needs `app.flow`) asks the CI to stop a run and `pipelines_retry` (same parameters; `app.release` when the job deploys or the run was not on a work branch or an open pull request's head) runs it again; both are on the remote server, ask first, and answer the run with `action`. GitHub Actions and GitLab CI support them; Jenkins and Bitbucket Pipelines refuse with the reason.

`pipelines_link` (remote server) answers the app's CI link and the runs imported from it, newest first by start: the linked job's, else every job the app's deploy targets run on its CI server, with the code host's own CI (GitHub Actions, GitLab CI) next to a CI server. Each run names its `source` and `job`; `source` keeps one CI, and `sync` asks every one of them for new runs first.

### Catalog

Resource tools by server. `tests/mcp/test_catalog.py` checks that every `<resource>_<verb>` tool is a declared operation, that every deprecated name is registered and resolves to the same operation, and that a tool on both servers has the same name and read/write hint; `tests/mcp/test_prompts.py` and the API's brief tests check that no prompt names a deprecated tool.

| Resource | Both servers | Local server only | Remote server only |
|---|---|---|---|
| `releases` | `releases_create` |  | `releases_list`, `releases_get`, `releases_notes`, `releases_readiness`, `releases_prompt`, `releases_recheck` |
| `deployments` | `deployments_create`, `deployments_rollback`, `deployments_record` | `deployments_readiness` | `deployments_list`, `deployments_get`, `deployments_status`, `deployments_logs`, `deployments_wait`, `deployments_approvals`, `deployments_decide`, `deployments_migrate`, `deployments_prompt`, `deployments_brief`, `deployments_freezes` |
| `pipelines` | `pipelines_get`, `pipelines_runs`, `pipelines_logs`, `pipelines_queue` |  | `pipelines_list`, `pipelines_run`, `pipelines_cancel`, `pipelines_retry`, `pipelines_checks`, `pipelines_link`, `pipelines_prompt` |
| `scopes` | `scopes_list`, `scopes_get` |  | `scopes_create`, `scopes_update`, `scopes_delete` |
| `context` |  |  | `context_list`, `context_search`, `context_get`, `context_create`, `context_update`, `context_delete`, `context_proposals`, `context_save`, `context_discard` |
| `organizations` |  |  | `organizations_candidates`, `organizations_preview`, `organizations_import`, `organizations_whoami`, `organizations_list`, `organizations_leave` |
| `projects` |  | `projects_hooks`, `projects_init`, `projects_push`, `projects_install`, `projects_get` | `projects_preview`, `projects_plan`, `projects_delete`, `projects_list`, `projects_prompt`, `projects_create`, `projects_assign` |
| `teams` |  |  | `teams_list`, `teams_create`, `teams_update`, `teams_delete`, `teams_members_add`, `teams_members_update`, `teams_members_remove` |
| `members` |  |  | `members_list`, `members_role`, `members_remove`, `members_invitations_list`, `members_invitations_create`, `members_invitations_delete` |
| `plugins` |  |  | `plugins_options_update` |
| `apps` | `apps_diagnose`, `apps_cloud` |  | `apps_adopt`, `apps_suggest`, `apps_list`, `apps_add`, `apps_remove`, `apps_move`, `apps_sync`, `apps_get`, `apps_prompt`, `apps_init`, `apps_apply`, `apps_change`, `apps_manifest`, `apps_configure`, `apps_context`, `apps_commits`, `apps_tags` |
| `branches` | `branches_start`, `branches_audit`, `branches_push` | `branches_rules` | `branches_commit`, `branches_prompt`, `branches_list`, `branches_prune`, `branches_checkout`, `branches_sync`, `branches_issue`, `branches_protection`, `branches_protect` |
| `pull_requests` | `pull_requests_propose`, `pull_requests_open` |  | `pull_requests_fix`, `pull_requests_status`, `pull_requests_merge` |
| `access` |  |  | `access_audit`, `access_who`, `access_grant`, `access_revoke`, `access_offboard`, `access_sync` |
| `security` |  |  | `security_branches`, `security_settings`, `security_configure`, `security_defaults`, `security_standardize`, `security_list`, `security_scan`, `security_prompt`, `security_open` |
| `templates` | `templates_list` |  | `templates_prompt` |
| `feedback` |  |  | `feedback_send` |
| `hub` |  |  | `hub_search`, `hub_publish`, `hub_install` |
| `live` |  |  | `live_status` |
| `services` | `services_add` |  |  |
| `secrets` |  |  | `services_secrets_list`, `services_secrets_get`, `services_secrets_create`, `services_secrets_update`, `services_secrets_retry`, `services_secrets_delete`, `services_secrets_log`, `secrets_connections`, `services_secrets_tokens_list`, `services_secrets_tokens_delete`, `secrets_policy_get`, `secrets_policy_update` |
| `logs` |  |  | `logs_query`, `logs_tail` |
| `metrics` |  |  | `metrics_delivery`, `metrics_query` |
| `traces` |  |  | `traces_list` |
| `alerts` |  |  | `alerts_list` |

`traces_get` and `alerts_get` are declared but have no tool on either server yet; `logs_query`, `logs_tail`, `metrics_query`, `traces_list` and `alerts_list` are remote only. `deployments_readiness` (local) checks the working tree; `releases_readiness` (remote) reads the platform's check of a release: they answer different questions, so neither is an alias of the other.

`context_*` read and change the Markdown notes kept on an app (`app`, an id from `apps_list`) or on a project (`project`, id or slug); give one of the two. `context_search` matches its `query` case-insensitively in titles and bodies, `context_list` and `context_search` take a `tag`. A body is at most 8 KB. Reading takes what reading the app or project takes; `context_create` and `context_update` need `app.configure` (developer or higher, a write token); `context_delete` also needs the maintainer role or higher. The app and project context prompts carry the entries under *Team context*. `context_proposals` lists the entries agent sessions proposed from their closing summaries; none is in the context until `context_save` (with the user's edits, `app.configure`) puts it there, and `context_discard` drops it.

Not renamed: `list_hosts`, `set_app_host`, `list_ci_hosts`, `add_ci_host`, `test_ci_host` and `set_app_ci` stay as they are. They name CI and code hosts, which the platform resolves on its own and a public name does not expose; another change handles them.

### Feedback

`feedback_send` (`kind` bug, friction or idea; `title`; `what_happened`; `expected`; `tool_name`; `steps`) is only for feedback about Action Platform itself: a bug in the platform, a platform tool that fails or refuses without a reason the agent can act on, a flow that takes far more calls than it should, a capability the platform lacks. It is not for problems in the user's own project or apps. The platform files it as an issue on its own repository, labelled `agent-feedback`, with its own credentials, so the caller needs no access to that repository, and the issue carries no organization, project or user: tokens, secrets and email addresses in the text are replaced before it is filed. The same report sent twice answers the first issue (`duplicate: true`) while the API process lives, and a caller sends at most 20 an hour. It is always served with the orientation tools. It needs no configuration: the issue goes to `actionplatform/action-platform` with the host connection the platform already holds for the app registered for that repository. `AP_FEEDBACK_REPO` and `AP_FEEDBACK_TOKEN` override the repository and the token. A platform with no token for the repository answers that feedback is not enabled.

The local server (`action-platform mcp`) has its own `feedback_send`, with the same arguments, and so does the CLI: `action-platform feedback <kind> "<title>" --what-happened "..."`. It needs no platform, no login and no platform token: it files the issue from the machine as the user. With the GitHub CLI signed in (`gh auth login`) it runs `gh issue create`; otherwise with `GH_TOKEN` or `GITHUB_TOKEN` in the environment it uses the GitHub API; with neither it answers `{url, filed: false}`, a link that opens the report pre-filled on GitHub (the body is cut to fit the link and the answer says so), which the CLI opens in the browser when the session is interactive and the agent hands to the user. Filed, it answers `{number, url, duplicate}`: an open issue with the same fingerprint is answered instead of a new one. Tokens, secrets and email addresses are removed on the machine before anything leaves it, and a machine files at most 10 reports an hour, and a refusal past that says how many it used and in how many minutes it lifts.

### Agent sessions

`agent_sessions_create` (`app`, `provider`, `title`, `model`, `issue`, `branch`) registers the agent's own run on an app as the token's person and answers its id; `agent_sessions_update` moves it between `running` and `waiting` or changes its title, issue or branch; `agent_sessions_close` (`status` done, cancelled or failed, `summary`) ends it. `agent_sessions_list` (`status`, `actor`) and `agent_sessions_get` read them; read the open ones before starting work so two agents do not take the same issue; a project may limit who sees them (`agent_sessions_visibility` reads the setting, `agent_sessions_set_visibility` (`visibility` project, maintainers or owner) changes it), and the list, a session and its events then leave out what the caller may not see. `branches_start`, `branches_commit`, `branches_push`, `branches_issue`, `pull_requests_open` and `pull_requests_merge` take `session_id`: the call joins that session's timeline, which `agent_sessions_events` reads; `agent_sessions_record` (`kind` ci_run, test_result or note) adds what the agent saw itself. `events_poll` (`after`, `wait` at most 10 seconds, `kind` default `session`, empty for every kind) reads the organization's event stream once and answers the events with `last_id`, the `after` of the next call; a tool cannot hold the stream open, `action-platform events follow` does. See [Agent sessions](concept_agent_sessions.md).

### Live

`live_status` (`organization`) answers whether the token may publish to Live (`can_publish`, which needs scope `write`) and the projects it reaches with `enabled`, whether each shares its tasks and routines. It only reads: publishing is `action-platform live push`, which Action Studio runs, and is not an agent tool. See [CLI](use_cli.md#live).

### Pruning branches

`app_branches` (`id`) reads the app's remote branches from the code host: the last commit date, `pr_state` (open, merged, closed or none), `tip_is_pr_head` and the commits `ahead` of the default branch, besides the git-flow kind and any naming problem. `branches_prune` (`id`, `dry_run`, `include_closed`, `older_than_days`, `organization`) deletes the branches a merged pull request left behind: the pull request is merged and the tip is its head, or the tip only adds platform bump commits (`chore(platform)` or `chore(release)`). It never deletes the default branch, a protected one, one a code host rule stops being deleted, or one with an open pull request. It defaults to a dry run that lists each branch with why; `dry_run=false` deletes and records the run in the app's jobs. Without `id` it covers every app of the organization the caller may flow on, and an app whose host cannot be read answers its `error` while the others go on. `include_closed` adds closed unmerged pull requests whose tip is the pull request head, listed first, and `older_than_days` limits them by the age of their last commit. It needs `app.flow`; the CLI is `action-platform branches prune [--app | --all] --yes`.

### Plugin options

`plugins_options_update` (`plugin`, `options`) sets plain options of one of the organization's plugins, as Configure on its Connect card does, for example `registry_username` of `dokploy`: the keys named change, the others keep what they hold, and the plugin's connection is checked again. A secret option, such as `registry_password` or an API key, is refused before anything is sent, with where the user enters it (the web app, Plugins, Configure): no tool takes a secret value and none returns one; an answer lists the plain values and the names of the secrets kept. It needs `org.manage`. The CLI is `action-platform plugins options update <plugin> KEY=VALUE... --yes`.

### Secrets

`services_secrets_list` (`app`) reads an app's secrets: name, version, who changed it and, per scope, `pending`, `applied` or `failed` with the error; `services_secrets_get` (`app`, `secret`, a name or an id) reads one. `services_secrets_create` (`app`, `name`, `value`, `scopes`) registers a new secret on one or several scopes through the organization's default connection and refuses a name the app already has; `services_secrets_update` (`app`, `secret`, `value`, `scopes`) writes a new version, on the same scopes when `scopes` is left out, a scope left out of `scopes` losing its value; `services_secrets_retry` (`app`, `secret`, `scope`, `value`) writes a failed scope again, copying the current version from an applied scope when no value is given; `services_secrets_delete` (`app`, `secret`) removes it from every scope. The old `secrets_list`, `secrets_set` (create or update by name), `secrets_retry`, `secrets_delete` and `secrets_log` still answer, marked deprecated. `services_secrets_log` reads the access log and `secrets_connections` the organization's connections and installed backends. `services_secrets_tokens_list` lists the app's runtime tokens and `services_secrets_tokens_delete` (`app`, `id`) revokes one; `secrets_policy_get` reads the organization's maximum token lifetime and `secrets_policy_update` (`runtime_token_max_days`, null lifts it) changes it; No MCP tool issues a runtime token, so a token never enters the conversation: the user issues one with `action-platform services secrets tokens create` or on the web, and the application sends it to `GET /api/v1/runtime/secrets` (through the SDK), the only way a value is read. The value goes to the backend only: no tool, answer or log carries it back. Reading needs secrets.view; create, update and retry need secrets.write (and app.release for a scope of criticality medium or above), delete secrets.delete, the access log secrets.audit, issuing and revoking tokens secrets.token; writes and tokens also need the secrets service on the app (`services_add` with `secrets`); connections need org.manage. See [Secrets](concept_secrets.md).

### Hub

`hub_search` (`query`, `kind`, `scope`, `target`) lists the skills, plugins and assets of the organization the caller reaches, read-only (`hub.read`). `hub_publish` takes a local folder (`path`) or an inline package (`files`, relative path to text) with its manifest at the root, lints it with the rules the platform applies on upload, and publishes a new version (`hub.publish`); `version` defaults to the manifest's and must be above the newest one, `targets` defaults to the ones a skill declares. `hub_install` (`item`, `version`, `target`, `scope`, `path`, `force`) puts a skill into its target's folder, a plugin through pip or an asset into `path` on the machine the server runs on. Both default to `dry_run=true`: publish lints and reads the platform and sends nothing, install answers the platform's plan, the destination and whether it exists, and writes nothing. With `dry_run=false` an install checks the download against the planned sha256 first, and replaces an existing folder only with `force`. A quality gate rejection, a version that is not newer and a refusal from the platform (missing permission, quota) are reported as they are. Load them alone with `--toolsets hub`.

## Finding your way

Every tool that changes something or previews a change answers with `next_steps`: the tools that usually follow it, each with the reason (`{"tool": "releases_readiness", "reason": "next in 'cut and deploy a release'"}`). A dry run lists the same tool again, to call with `dry_run=false` once the user agreed. The steps come from the usual flows `capabilities` lists, so a change to a flow changes them; reads and failures carry none. Structured clients read the field, the others the last text block of the answer.

`next_actions` (`id` on the remote server, `project` locally) answers where an app stands in the flow and what to call next, and never writes. The stage is one of `no_branch`, `branch_started`, `branch_with_changes`, `pull_request_open`, `pull_request_merged`, `release_cut`, `readiness_blocked`, `frozen`, `waiting_approval` or `deployed`; `actions` lists the tools to call, each with a reason, `also` the other stages that hold (the first one in this order is the one to act on: an approval request that waits, a freeze or a blocked readiness that holds the newest release, a merge no release followed, a release not deployed, an open pull request, a work branch), and `facts` what was read: the checkout's branch and whether it has changes, the pull requests of the app, its newest release, the deployments, the readiness of the release per scope, the freezes that hold now and the pending approvals. A fact the caller may not read is named under `unknown` and left out of the decision. The local variant reads git only (branch, changes, commits past the base), so it answers `no_branch`, `branch_started` or `branch_with_changes`; the rest of the facts are the remote server's.

Both servers answer `capabilities`: every tool grouped by domain (`orient`, `organization`, `apps`, `git_flow`, `release`, `deploy`, `ci`, `access`, `security`, `hub`, `observe`) with a one-line summary, whether it writes, and the usual flows such as "ship a change" and "cut and deploy a release". `capabilities(domain="release")` narrows it; deprecated names are left out unless `include_deprecated=true`. `mcp_doctor` checks the server: its version, how many tools it serves and how many are deprecated names, and on the hosted server that the platform answers and the client is recent enough.

The concept pages are served as resources too: every `docs/concept_*.md` is `mcp://docs/<topic>` (`mcp://docs/freezes`, `mcp://docs/approvals`, `mcp://docs/scopes`, `mcp://docs/git-flow`, and so on, the page name without `concept_` and with dashes), both servers list them under `docs` in `capabilities`, and each tool that relies on one links it as `docs` in its `capabilities` row. A test fails when a concept page is missing from the index. The wheel ships the pages next to the library.

The same data is served as resources: `mcp://capabilities`, `mcp://glossary` (the words the tools use, also [concept_glossary](concept_glossary.md): token scope against deploy scope, stage, criticality, release, readiness, freeze, approval, hub) and `mcp://whats-new` (the tools each library version added).

A client that wants fewer tools in its context starts the server with `--toolsets`, a comma-separated list of the domains above: `action-platform mcp --remote --toolsets release,deploy` serves those domains plus orientation (`capabilities`, `mcp_doctor`).

## Permissions

The remote server decides every call as the account's role, narrowed by the token's scope and reach. A refused call names the missing permission, says which role grants it and which token scope carries it, and points to `organizations_whoami`, which shows the caller's role, the token's scope and what it can do (`can`); a token that is missing, expired or revoked is told to log in again. The permissions the tool descriptions name, and the tools that need each:

<!-- permissions:start -->
| Permission | Tools |
|---|---|
| `app.configure` | `apps_apply`, `apps_configure`, `branches_commit`, `branches_protect`, `context_create`, `context_delete`, `context_discard`, `context_save`, `context_update`, `services_add` |
| `app.flow` | `agent_sessions_close`, `agent_sessions_create`, `agent_sessions_record`, `agent_sessions_update`, `branches_checkout`, `branches_issue`, `branches_prune`, `branches_push`, `branches_start`, `pipelines_cancel`, `pipelines_retry`, `pipelines_run`, `pull_requests_fix`, `pull_requests_open`, `security_open` |
| `app.release` | `apps_apply`, `apps_cloud`, `apps_configure`, `branches_sync`, `deployments_create`, `deployments_migrate`, `deployments_record`, `deployments_rollback`, `pull_requests_merge`, `releases_create`, `releases_notes`, `releases_recheck`, `services_add`, `set_app_ci` |
| `app.sync` | `apps_sync`, `security_scan` |
| `connect.manage` | `add_ci_host`, `plugins_options_update`, `secrets_connections`, `test_connection` |
| `hub.publish` | `hub_publish` |
| `hub.read` | `hub_install`, `hub_search` |
| `org.manage` | `access_audit`, `access_grant`, `access_offboard`, `access_revoke`, `access_sync`, `access_who`, `members_invitations_create`, `members_invitations_delete`, `members_invitations_list`, `members_remove`, `members_role`, `organizations_candidates`, `organizations_import`, `organizations_preview`, `security_branches`, `security_configure`, `security_defaults`, `security_settings`, `security_standardize`, `teams_create`, `teams_delete`, `teams_update` |
| `project.manage` | `agent_sessions_set_visibility`, `apps_add`, `apps_adopt`, `apps_archive`, `apps_init`, `apps_move`, `apps_remove`, `apps_suggest`, `projects_archive`, `projects_assign`, `projects_create`, `projects_delete`, `projects_plan`, `projects_preview`, `scopes_create`, `scopes_delete`, `scopes_update`, `set_app_host` |
| `secrets.audit` | `services_secrets_log` |
| `secrets.delete` | `services_secrets_delete` |
| `secrets.token` | `services_secrets_tokens_delete` |
| `secrets.view` | `services_secrets_get`, `services_secrets_list`, `services_secrets_tokens_list` |
| `secrets.write` | `services_secrets_create`, `services_secrets_retry`, `services_secrets_update` |
| `settings.manage` | `secrets_policy_get`, `secrets_policy_update`, `set_protection_default` |
| `team.manage` | `teams_members_add`, `teams_members_remove`, `teams_members_update` |
<!-- permissions:end -->

Roles come in two layers. The organization role is `owner`, `admin` or `member`. A `member` reaches only the projects of the teams they belong to, with the team role: `maintainer`, `deployer`, `developer` or `viewer`. The token's scope (`read`, `write`, `release`, `admin`) can only narrow what the role allows; `organizations_whoami` shows the result in `can`.

## Workflows

| Goal | Tools in order |
|---|---|
| Ship a change | `branches_issue`, `branches_start`, `branches_commit`, `branches_audit`, `pull_requests_propose`, `pull_requests_open`, `pull_requests_merge` |
| Cut and deploy a release | `releases_create` (dry run, then real), `releases_readiness`, `deployments_create` (dry run, then real), `deployments_wait`, `apps_diagnose` |
| Undo a deploy | `deployments_list`, `deployments_rollback`, `apps_diagnose` |
| Bring in an existing repository | `projects_preview`, `projects_plan`, `apps_adopt` |
| Publish and install a skill | `hub_search`, `hub_publish` (dry run, then real), `hub_install` (dry run, then real) |
| Understand a failing deploy | `deployments_status`, `deployments_logs`, `deployments_prompt` |
| Fix a failing CI run | `pipelines_checks`, `pipelines_logs`, `pipelines_prompt` or `pull_requests_fix` |

`capabilities` lists the same flows. The prompts `new_app`, `ship_change`, `cut_release`, `deploy_app`, `adopt_organization`, `adopt_repository`, `orient`, `review_access`, `manage_members`, `fix_vulnerabilities`, `unblock`, `fix_ci` and `delivery_review` walk through them on the remote server.

## Troubleshooting

| What you see | What it means | What to do |
|---|---|---|
| A refusal that names a permission | The role or the token's scope does not allow it | `organizations_whoami` shows `can`; ask for the role, or log in again with a wider `--scope`. Do not look for another tool |
| `frozen` (409) | A freeze window holds that destination | `deployments_freezes` shows the window and who set it |
| `waiting for approval: <id>` | The policy holds the change until approvers decide | `deployments_approvals` shows it; `deployments_decide` approves or rejects |
| `no scope '<name>'` | The app has no deploy scope of that name | `scopes_list` shows the names; `scopes_create` makes one |
| `profile ... is not logged in` | The server acts on several platforms and that profile has no token | Run the `action-platform --profile <name> login` command it prints |
| Tools missing or named `list_apps`, `release` | The server is older than the client, or the names are deprecated | `mcp_doctor` reports it; restart with `uvx --refresh --from "action-platform[mcp]" action-platform-mcp --remote` |
| A long operation answers its `status` | It still runs after fifteen minutes | The resource tool shows the result once it ends: `apps_get`, `projects_plan`, `releases_readiness`, `security_list` |

## Rules the server states

Both servers hand the client the same rules in their instructions, and the skills repeat them:

- git-flow always — no commits on `main`, `master` or `develop`; every change on a `<kind>/<code>[-slug]` branch from `branches_start`; a pull request only after `branches_audit` passes and the user approved the `pull_requests_propose` preview; Conventional Commits, one commit per concern;
- the platform is reached only through the tools — never its HTTP API, the web app or the code host's API directly (no `curl`, `fetch`, `gh api`, hand-written requests), never its tokens, never `git push` / `gh pr create` / a deploy command to bypass a tool: the tools carry the role, the scope and the audit trail;
- anything that leaves the machine — push, pull request, release, deploy, rollback, removing an app or a project, deleting a repository — is shown first and waits for an explicit yes; dry runs first;
- a refusal is reported with its reason and the agent stops; it does not look for a way around the permission.

Orientation tools on the remote server: `organizations_whoami` (account, organization, organization role, `teams` with your role in each, token scope and reach, resulting permissions), `apps_context` (matches the local checkout's git remote to a platform app and says what the token may do there; it carries your organization role and the teams with your role in each), `organizations_list` (every organization with your role, your teams with the role in each and the scopes a token could get), `projects_list` (the projects you reach, with their team and apps), `teams_list` (each member with the team role, and the team's projects you reach), `members_list` (organization role and, per team, the team role). When the token spans every organization these take an `organization` argument (id or slug); `apps_list` and `projects_list` answer across all of them without it. An agent asked "what can I do here?" answers from these without guessing. Management tools — `projects_create`, `teams_create`, `teams_update`, `teams_delete`, `teams_members_add`, `teams_members_update`, `teams_members_remove`, `projects_assign`, `members_role`, `members_remove`, `members_invitations_list`, `members_invitations_create`, `members_invitations_delete` — need the matching permission (`project.manage`, `team.manage` or `org.manage`) and an `admin`-scoped token that is not limited to a project or app; only an owner removes an owner or gives the owner role. `organizations_leave` takes the token's own person out of the organization and its teams, with a token that may write and is not limited to a project or app; the last owner cannot leave. `projects_create` takes `team_id`: an owner or admin picks any team or none, a maintainer only a team they maintain. `teams_members_add` takes a team `role` (`maintainer`, `deployer`, `developer` or `viewer`, default `developer`) and `teams_role(team_id, user_id, role)` changes it; owners, admins and the team's maintainers do both. `members_role` takes only `owner`, `admin` or `member`. `members_invitations_create` takes the organization `role` and, for a `member`, `teams` — a list of `{team_id, role}`, at least one. `members_invitations_create` answers with the invitation's `link`, which the person opens to sign in or sign up with the invited email; the platform also emails that link when `AP_SMTP_HOST` is set, and resending it is a web or API action (`POST /api/v1/invitations/{id}/resend`), not a tool. `organizations_import` invites its `people` the same way, and `members_invitations_list` has their links.

Access tools — `access_audit`, `access_who`, `access_grant`, `access_revoke`, `access_offboard`, `access_sync` — keep the organization's members, roles and teams in line with who has access on its services — GitHub, built into the platform, and those its plugins own ([service access](concept_service_access.md)). They need `org.manage` and an `admin`-scoped token; every change is a dry run until `apply` is true. `security_branches` and `security_settings` read, through the code host the organization has connected (`host` picks one: `github`, `gitlab`, `bitbucket`), the protection of each repository's default branch and each repository's settings; a host that does not provide them answers with the hosts that do. They need `org.manage` too. `security_configure` turns `delete_branch_on_merge` and `allow_auto_merge` on or off across the repositories (a dry run until `apply` is true, held for an approval when the `repo_settings` policy is on). `security_defaults` and `security_standardize` read and replace the organization's default: the settings written on a repository when its app is added or imported (not on repositories that exist), recorded in the audit trail. `github_branch_protection` and `github_repo_settings` are deprecated aliases that read GitHub only. They exist only on the remote server: the credentials of each service stay sealed on the platform.

`branches_prompt` (`id`) answers the Markdown brief that makes any coding agent fix a branch that fails `branches_audit`: the branch name and commits that break the rules, how to rename the branch and reword the commits, and the re-audit.

With a `develop` branch, `branches_audit` (both servers) also answers `stable` and `behind`: the commits of `main`/`master` that `develop` lacks, with their subjects — from the last fetch on the local server — and never fails on them. `branches_sync` (`id`, remote server, `app.release` and a `releases_create`-scoped token) brings the stable branch back into `develop`: the dry run (the default) answers what the code host's compare shows on the stable branch and not on `develop` (merge commits left out), the `chore/sync-<main>-<sha>` branch it would open and the back-merge already open; `dry_run=false` runs the `back_merge` job that opens the pull request into `develop`, followed like a merge — it answers `status` (`waiting`, `pending` with its `reason`, or `skipped` when `develop` already holds every change or one is open), the back-merge `id` and `pr_number`. In the organization's auto mode the platform merges it once its gates pass; see [Automatic back-merge](concept_git_flow.md#automatic-back-merge). A `releases_create` from a branch that lacks commits of the stable branch is refused, its dry run included, with the missing commits listed.

On the remote server `branches_audit` (`id`) audits the platform's clone of the app, which holds only what reached the remote: commits made in a local checkout are not in it, and its `checked` field says so. Pass `project` (a local checkout's path) to audit that checkout's current branch and the commits made on the machine instead — the same check `branches_push` applies before it sends them; `checked` then names the checkout.

On the local server `branches_audit` also answers `hooks`: the installed git hooks that would fail (not executable, calling a script that does not exist, interpreter gone). It never fails the audit on them; `projects_hooks` rewrites the hooks and refuses, naming the hook, when what it wrote would still fail.

Internal tools: `job_status`, `job_logs`, `test_connection` and `connection_fix_prompt` are not in the catalog. They are served only when the MCP server starts with the hidden `--admin` option, as the CLI keeps the same internals under the hidden `action-platform admin`; the resource tools (`deployments_status`, `deployments_logs`, `releases_readiness`) are the public way. `projects_preview`, `organizations_import`, `releases_recheck` and `security_scan` wait for the platform and answer their result (the plan, what the import did, the release's readiness, the project's vulnerabilities); one still running after fifteen minutes answers its `status` and a message naming the tool that shows the result once it ends.

Adopting what already exists, on the remote server: `organizations_candidates` and `organizations_preview` show a GitHub organization's, GitLab group's or Bitbucket workspace's repositories, projects, teams and people, with what the host cannot provide; `organizations_import` brings the picked ones in, waits for the import and answers what it did; `list_ci_hosts`, `add_ci_host` (the token is read from an environment variable the user names on the machine running the server, never typed into the chat) and `test_ci_host` manage Jenkins servers (`org.manage`); `set_app_ci` points an app at the job that already builds it, `pipelines_link` (`sync=true` asks for new runs) and `pipelines_run` read and start it, `pipelines_checks` reads the checks of a branch, commit or pull request (GitHub Actions: each with the run and job to read), `pipelines_list` lists the app's pipelines, `pipelines_runs` (`status`, `pipeline`, `limit`) its runs newest first, `pipelines_get` reads one run live from the CI — status, stages, masked parameters and `waiting`, why a queued run has not started (the latest run when no number is given) — and `pipelines_queue` the queue and executors of the CI server the app is linked to, a job outside the caller's reach left anonymous; both use the platform's credentials, none on the machine; `pipelines_logs` reads a run's log live from the CI (the latest failed run when no number is given; `tail=true` reads its end, `limit` caps the answer in bytes, 64 KB by default, and Jenkins console annotations are stripped), `pipelines_prompt` (`number`, `job`; the latest failed run when no number is given) answers the Markdown brief that makes any coding agent fix a failed run; `list_hosts` and `set_app_host` choose which code host an app's clone uses; `projects_preview` (`project`, optional `apps`, `type`, `ci`, `language`, per-app `overrides`) runs the project's install dry run, waits for it and answers its plan (`project.manage`); an installed app whose `platform.toml` declares other values than the ones passed reads as `update` with its `changes`, `projects_plan` (`project`, optional `job`) reads the plan of the newest finished one, and `apps_adopt` (`id`, optional `job`) turns one app's plan into the brief to install it locally; `apps_suggest` (`id`, then `job`) asks the organization's AI provider, when Settings → AI is on, to propose an app's install settings and CI mapping from its existing CI and build files (`project.manage`): the first call starts it and answers the job id, the call with `job` reads the proposal and what the platform's check dropped; nothing is applied; `branches_protection` (`refresh=true` reads the host now) says what the app's code host enforces of git-flow, rule by rule — native, check-based or inactive with the reason — and `branches_protect` applies the rules (`enforce=true` keeps them, reapplied on drift; `app.configure`) — see [git-flow on the code host](concept_git_flow.md#enforced-on-the-code-host); `protection_default` reads the organization's default for apps that set nothing of their own and `set_protection_default` (`enforce`, `organization`; `org.manage`) changes it, turning it on queues the sweep that applies the rules, and an app added or imported afterwards reports `enforce: true` with `source: organization`; `security_list` lists the known vulnerabilities (OSV.dev) in the dependencies of a project's apps, fix first, `security_scan` scans them now (`app.sync`), and `security_prompt` (`filter`, `vuln`, `app`) answers the Markdown brief that makes any coding agent fix them; `projects_prompt` answers the Markdown brief to start work on a project (its apps with type, stack and repository, shared deploy targets and scopes, what runs where, open vulnerabilities per app, recent activity, the git-flow rules); `security_open` (`app`) has the platform open the fix pull request itself (`app.flow`) and answers the open one or the job to follow. `metrics_delivery` (without `project` and `organization` it names the only organization the caller's projects belong to; `section` = `overview`, `delivery` (the default) or `risk`, `since` = `7d`, `30d` (the default) or `90d`, optional `project`, `page`, `per_page`) answers the management dashboard over the projects the caller sees, the organization's or one project's: the same figures as the web's Overview, Delivery and Risk tabs, with package and version null for a viewer and the team comparison only for owner and admin (see [API › Insights](use_api.md#insights)); `insights` (`period` = 7, 30 or 90, `overview` by default) is its deprecated name and keeps its parameters. `logs_query` (`id`, `scope`, `since` minutes up to 1440, `limit` up to 500, `filter`), `logs_tail` (`id`, `scope`, `after` epoch ms, the last timestamp a previous call returned; the last 15 minutes without it), `traces_list`, `alerts_list` and `metrics_query` (`id`, `scope`, `metric` = `cpu`, `memory`, `requests`, `errors` or `latency`, `since` minutes up to 1440; the answer has one series per target: name, unit and points) read the app's logs, traces, alerts and metrics in one scope through what its deploy target resolves; each answers per target, and `available: false` with `detail` (`no observability source for this app`) when nothing reads that signal for the app. `deployments_approvals` (`status` pending by default, `history` or one status; optional `project`) lists the [approval requests](concept_approvals.md) the caller may decide or made, with who may decide, how many approvals they need, when they expire and what their approvers were shown; `deployments_decide` (`id`, `decision` = `approve` or `reject`, optional `note`) decides one as the caller, with the same rules as the web (the requester — a token counts as its owner — cannot approve their own request while another approver exists). During a freeze `deployments_create` and `deployments_rollback` answer `409` (code `frozen`) unless the release is a hotfix: with `dry_run=false` and a `reason` it opens an approval request. `deployments_create`, `deployments_rollback`, `releases_create` and `pull_requests_merge` (into main/master) held by an approval policy answer at once with the job, `approval` and `message` (`waiting for approval: <id>`); nothing ships before the request is approved. `teams_members_add`, `teams_members_update`, `teams_members_remove`, `projects_assign`, `scopes_create`, `scopes_update`, `scopes_delete` and `branches_protect` with `enforce` answer with `approval` and `message` alone when the policy holds team membership or app settings changes: nothing changes until the request is approved. `deployments_freezes` (optional `project`, `app`) lists the [freeze windows](concept_freezes.md) the caller sees, read-only, as `GET /api/v1/freezes` does: the organization's time zone, each freeze with when it holds (wall-clock in that zone), the criticalities and apps it holds and `can_edit`; with `project` only the organization-wide freezes and that project's, with `app` only those that also hold every app or that one. `pull_requests_fix` (`app`, `kind` = `security` or `ci`, with `run` and `job` for a failed CI run) starts the organization's AI agent on what that pull request cannot fix, or on a failed run (`app.flow`, AI on with a key under Settings → AI), in the organization's mode: in CI mode (the default) the agent reads and writes files through the code host and nothing runs on the platform; the platform opens an issue and a draft pull request labelled `ai-fix`, the app's CI tests it, green marks it ready for review, red starts another attempt on the same branch (3 in all), and no CI reported leaves it unverified; with `pull_request` (`kind` = `security`, CI mode) the run goes on the branch of that open fix pull request of the app instead: it commits there after the git-flow checks, opens no issue, branch or pull request, and the pull request's CI decides the same way; a pull request that is not an open fix of the app, is closed, merged or from a fork, or sits on a host CI mode does not support is refused with the reason, and sandbox mode refuses it too, since it opens its own pull request. A security fix that needs a lockfile regenerated is refused without `pull_request` in favour of `security_open`, or of the app's open fix pull request, which already holds the lockfile change. In sandbox mode (only while a worker's sandbox is ready) it works in a sandbox on the platform's worker and the platform opens the pull request only when the app's tests pass. It answers `job_id`, `mode` and `status`; a second start of the same target answers the active run. `pull_requests_status` (`app`, `job_id`) reads how a run stands — `waiting_ci`, `ready`, `unverified`, `pr_opened`, `no_pr`, `failed`, `cancelled` or still `queued`/`running`, the attempt, the issue, the pull request and the steps it went through — since in CI mode the run ends while CI runs. `templates_prompt` (`type`, `template`, `stack`) answers the Markdown brief that makes any coding agent create an app from one template and take its first release to a scope. `apps_prompt` (`id`) answers the Markdown brief that readies any coding agent to work on an app: repository and branches, stack, scopes with what runs in each, CI, git-flow rules, vulnerability counts, recent releases and deployments and the tools to start with. Each tool calls the same `/api/v1` route as the web, so the role and the token's scope are checked there.

Remote editing follows the same loop as the web app: `apps_configure` / `apps_cloud` / `services_add` change the workspace (the workspace), `branches_commit` commits — on a new `<kind>/<code>` branch with `branch_kind` + `branch_code` when the clone sits on a protected branch — and, with `pull_request=true`, pushes and opens the PR in one call. The web app's `/api/v1` proxy injects the organization's code-host credentials, so private repositories, pushes and pull requests work without any token on the client.

`apps_apply` (`project`, `app`, `overlay?`, `mode?`, `release?`, `scope?`) is the web app's Apply dialog: it applies the overlay of the deploy target `overlay` names (without one, it takes the app's other pending changes) and starts a change run that opens an issue, commits on `chore/<issue>-<slug>` from the git-flow base through the code host's API, audits git-flow and opens the pull request. `manual` stops there — merge it with `pull_requests_merge` once its plan is ok, then `releases_create` and `deployments_create`; `automatic` waits on the pull request's CI with no worker held, merges it through the same gates as `pull_requests_merge` and, with `releases_create`, cuts a patch release, then with `scope` deploys it once readiness passes. Without `mode` the organization's default applies (Settings → Git rules, Manual until changed). A gate that refuses stops the run at that step with the reason and leaves the pull request open. It needs `app.configure` and `app.flow`, and `app.release` for `automatic` or `releases_create`. `apps_change` (`run_id`) reads how the run stands: its status, reason, issue, pull request, release tag, release and deploy jobs, and the timeline of `events`.

Point Claude Code at a hosted platform:

```json
{ "mcpServers": { "platform": { "command": "action-platform", "args": ["mcp", "--remote"] } } }
```

### Several platforms in one server

A [profile](use_cli.md) keeps its own server and token. Log each one in, then start one server with every profile (`--profile` repeats; without it, `AP_MCP_PROFILES=cloud,stackin` lists them):

```bash
action-platform --profile cloud login https://<cloud-platform>
action-platform --profile stackin login https://<stackin-platform>
```

```json
{ "mcpServers": { "platform": { "command": "action-platform-mcp", "args": ["--profile", "cloud", "--profile", "stackin"] } } }
```

`--profile` implies `--remote`. With one profile the server is the one above, acting on that profile. With two or more every remote tool takes an optional `profile` argument: without it the tool acts on the first profile listed (`cloud` here), with `profile="stackin"` on that profile's server with its token. An unknown name is refused with the valid ones; a profile that is not logged in is refused with the command that logs it in, and the call never moves to another profile. `organizations_whoami` adds `profile` (the one it answered for) and `profiles`: each one's `name`, `server`, `logged_in` and `default`, never a token. `action-platform mcp --profile NAME` passes the same flag.
