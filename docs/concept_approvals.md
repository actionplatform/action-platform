# Approvals

An **approval policy** says, per action, whether it waits for an approval, who approves it and how many approvals it needs. An **approval request** is one action waiting for that decision. The policy decides, never the request: a deploy cannot opt out of an approval its scope's policy asks for.

The platform holds every action of the policy for an approval: deploys, rollbacks, releases, merges to the default branch, team membership changes and app settings changes. Each row is `enforced: true`.

The CLI's `deploy`, `rollback` and `release` and the local MCP server's tools of the same names obey it on a [linked project](use_cli.md#on-a-linked-project) (logged in, and the checkout's git remote is an app on the platform): they run on the platform and a held one prints `waiting for approval: <id>`; `merge` always goes through the platform. An unlinked project runs them locally, with no approval. No action of the policy holds a tear-down: `action-platform destroy` on a linked project (`POST …/scopes/{name}/destroy`) and **Delete stacks** answer to permissions and freezes, never wait for an approval.

## Policies

An organization has one policy; a project may keep its own, which can only make the organization's stricter for that project (`source` says which applies: `project`, `organization`, or `default` when nothing was saved). With nothing saved no action waits, as before approvals existed.

### A project's policy only hardens the organization's

What applies to a project with its own policy is the organization's policy merged with the project's, the stricter value of each field winning. The merge happens every time a policy is read, so a stricter organization policy saved later wins over every stored override, and an override saved before this rule never weakens the organization's.

| Field | Stricter value | `PUT` refuses (`422`) |
|---|---|---|
| `enabled` | on in either | off where the organization has it on |
| `required` | the higher one | fewer than the organization's |
| `expires_hours` | the shorter one, per scope criticality (empty counts as the action's default: 24 h for a deploy or rollback to a critical or high scope) | longer than the organization's on any criticality |
| `no_self_approval`, `email_approvers` | on in either | off where the organization has it on |
| approvers (`roles`, `member_ids`) | the project's approvers that the organization's row also resolves to | a role the organization's row does not name, or a member who is neither named by it nor holds one of its roles in the project's team |

- An action the organization leaves off is the project's to decide: it may hold it with any approvers.
- An action the organization holds and the project's row leaves off (an override saved before this rule) applies the organization's row as it is.
- When both hold an action, a request resolves to the people both rows resolve to on the project: the project's approvers, minus anyone the organization's row would not reach. When the two sets do not meet, the action resolves to nobody and its requests stay blocked until they expire (the safer reading: neither policy is widened to make room for the other). The preview warns with `outside_organization`.
- `PUT /api/v1/approval-policies?project=` answers `422` naming every field that would relax the organization's (`release.required: at least 2 approvals; rules.no_self_approval: …`) and saves nothing. With nothing saved for the organization, its defaults (`no_self_approval` and `email_approvers` on) are what a project hardens.
- `GET /api/v1/approval-policies?project=` answers what applies (merged), `organization` (the policy it hardens) and `ineffective`: the fields of the stored override that would relax it and so do not apply. The Policies page, on a project, keeps those controls on with **Set by the organization policy**, offers only approvers the organization's row reaches, and lists the ineffective fields.

Overrides already stored are not rewritten: nothing is migrated, the merge makes their relaxing fields ineffective, and dropping or saving the override again clears them. To count the stored overrides that relax their organization's switches, approvals or rules (read only, on PostgreSQL, where these tables are in the `governance` schema; on SQLite or MySQL drop the `governance.` prefix):

```sql
SELECT count(*) FROM governance.approval_policy_set p
JOIN governance.approval_policy_set o ON o.organization_id = p.organization_id AND o.project_id IS NULL
WHERE p.project_id IS NOT NULL AND (
  (o.no_self_approval AND NOT p.no_self_approval)
  OR (o.email_approvers AND NOT p.email_approvers)
  OR EXISTS (
    SELECT 1 FROM governance.approval_policy op
    LEFT JOIN governance.approval_policy pp ON pp.set_id = p.id AND pp.action = op.action
    WHERE op.set_id = o.id AND op.enabled
      AND (pp.id IS NULL OR NOT pp.enabled OR pp.required < op.required)
  )
);
```

Approvers and expiries depend on the team and the defaults; `ineffective` on each project's policy names those.

| Action | Kind | Held today | Default expiry |
|---|---|---|---|
| `deploy_critical` | deploy to a scope of criticality `critical` | yes | 24 h |
| `deploy_high_medium` | deploy to a scope of criticality `high` or `medium` | yes | 24 h on `high`, 48 h on `medium` |
| `deploy_test_low` | deploy to a scope of criticality `test` or `low` | yes | 48 h |
| `rollback` | deploy of a release older than the one the scope runs | yes | 24 h on `critical` and `high`, 48 h otherwise |
| `release` | create a version and a tag | yes | 48 h |
| `merge` | merge to the default branch (promotion and hotfix pull requests) | yes | 48 h |
| `team_membership` | add a member, change a team role, remove a member, assign a project's team | yes | 7 days |
| `app_settings` | scopes, deploy targets, branch protection | yes | 7 days |
| `repo_settings` | repository settings on the code host, such as deleting head branches on merge | yes | 7 days |

Each row: `enabled`, `roles` (`maintainer`, `deployer`, `developer` — never `viewer`), `member_ids` (members of the team that owns the project), `required` approvals (1 to 3), and `expires_hours` (1 to 720, empty for the default). The rules of a policy: `email_approvers` (the approvers get an e-mail when a request opens, and a reminder) and `no_self_approval` (the requester cannot approve their own request, unless they are its only approver).

Saving the organization's policy takes `org.manage`; saving or dropping a project's takes `project.manage` on that project, and a project's can only harden the organization's. New requests follow the saved policy; an open request keeps the one it opened with.

## Who approves

On a project owned by a team, a request goes to the members of that team who hold the roles the row names, plus the members it names. The organization's owners and admins approve only a project with **no team**: its requests escalate to them. A role nobody holds in the team adds nobody and does not escalate: a request with no approver stays blocked until it expires.

The requester cannot approve their own request while another approver exists; when they are the only one, they can. A request made by an agent session (an MCP or CLI token) is the request of the person who owns the token, for this rule and everywhere else.

`GET /api/v1/approval-policies/preview` shows who each action resolves to today on each project, and warns when no approver is selected (`no_approver`), a role has nobody in the team (`empty_role`), a named member is not in the team (`not_in_team`), more approvals are needed than people (`required_exceeds`), or the project has no team (`escalated`; `no_people` when the organization has no owner or admin to escalate to).

## A deploy that waits

```mermaid
flowchart LR
    D["POST apps/{id}/deploy"] --> P{policy of the scope's criticality,<br/>rollback row, freeze hotfix,<br/>or safety.manual_approval}
    P -->|no| J[deploy job]
    P -->|yes| R[approval request<br/>approvers, policy and shown state kept]
    R --> J2["deploy job: dry run kept on the request,<br/>deployment waits in awaiting_approval"]
    J2 -->|approved| S[next step runs]
    J2 -->|rejected · expired · cancelled| A[deployment aborted]
```

- The gate and the deploy job both read the policy of the scope's criticality, or the `rollback` row when the version is older than the one live on the scope. When it asks for an approval, the deploy's `safety` gets `manual_approval: true` and loses `skip_approval_on_first_deploy`, whatever the request sent; the request may add an approval (`manual_approval: true`), never remove one. A deploy queued without the gate (a change run in automatic mode) is held the same way by its job.
- A [hotfix during a freeze](concept_freezes.md) waits for a request from the policy of the scope's criticality, even when that row is off. It names a `reason`, which the request keeps as `snapshot.reason` for its approvers.
- The deploy answers `202` with `approval` (the request id) and `message: "waiting for approval: <id>"`; the job's result carries both. Nothing ships until the request is approved.
- The deployment uses the existing `approval` step and waits in `awaiting_approval`, for targets the platform runs and for those it dispatches to a pipeline (`run_by = "jenkins"` with `observe = false`, `run_by = "github_actions"`): the pipeline is not started before the approval.
- The request keeps what the approvers see: the release's tag and commit, the newest release of its component, the newest commit of the app's branch, the readiness verdict and checks for the scope, the version live there, the deploy's dry run and its deployments. On approval the deploy runs exactly that, with `dry_run=false`.
- A new release, a new commit on the app's branch, or a readiness verdict other than the one shown **cancels** the request: the deployment is aborted and the requester asks again. A readiness still being checked when the request opened is filled in when it finishes, without cancelling.
- A freeze that starts holding the scope cancels the request of a release that is no hotfix, and its deployment is aborted.
- A request expires when nobody decided it in time; its deployment is aborted.
- `promote` on a deployment waiting for a request approves the request with the same rules; `abort` cancels it.

## A release that waits

- `POST apps/{id}/release` with `dry_run: false`, when the policy that applies to the app's project holds `release`, releases nothing: it opens a request, queues the release's dry run as its job, and answers `202` with `job`, `approval` and `message: "waiting for approval: <id>"`. The job's result carries the dry run and both fields.
- The request opens when that job finishes. It keeps what the approvers see: the `branch`, the commit it is at (`sha`), the `current` and `next` versions and the release's `dry_run` (changelog and steps); its title is `<app> <next> from <branch>`.
- On the last approval the release runs as a new job with `dry_run: false`, exactly as asked. That job plans it again first: a branch at another commit or another next version cancels the request and releases nothing. What it did lands on the request as `snapshot.outcome` (`ok`, `job`, `next` or `error`), and the request's `job_id` names it.
- A new commit on the branch, as the app's last sync saw it, cancels a pending request.
- A release job queued without the gate (a change run in automatic mode) is held by its job: it opens the request with the dry run shown and releases nothing; the change run stops there.

## A merge that waits

- `POST apps/{id}/merge` with `dry_run: false` into the stable branch (`main` or `master`), when the policy holds `merge`, merges nothing: like a release, it opens a request, queues the merge's dry run as its job and answers `202` with `job`, `approval` and `message: "waiting for approval: <id>"`. The gate reads the target branch from the imported pull request; one the platform has not imported yet is held by its merge job, whose result carries `approval` and `message`.
- The request keeps the pull request's `number`, `url`, `head` branch and its commit (`sha`), the `base`, the merge `method`, its `problems` and the `dry_run`; its title is `<app> #<number> → <base>`. A pull request that turns out to target another branch merges without a request.
- On the last approval the merge runs as a new job with `dry_run: false` after planning it again: a head at another commit cancels the request and merges nothing. The code host merges only that commit. `snapshot.outcome` says whether it `merged` and the `merge_sha`.
- A new commit on the pull request's head branch, as the app's last sync saw it, cancels a pending request.
- A change run in automatic mode merging into the stable branch while the policy holds `merge` queues the merge job, which opens the request, and stops; it merges nothing itself. Merging a run's pull request by hand (`POST …/change-runs/{run_id}/merge`) into the stable branch answers `409` while the policy holds `merge`: merge it as a pull request, which opens the request.

## A team change that waits

- `POST teams/{team}/members`, `PUT teams/{team}/members/{user}` and `DELETE teams/{team}/members/{user}` follow the **organization's** policy: a change to a team belongs to no project, so a project's override does not apply to it. The team being changed approves it, by the roles and members the row names.
- `PUT projects/{project}/team` follows that project's policy; the team that owns the project now approves it, or the organization's owners and admins when it has none.
- When the row is on, nothing changes: the call answers `202` with `approval` and `message: "waiting for approval: <id>"`. A call that would change nothing (the same role, a member already out) runs as before. Who may ask is unchanged: owners, admins and the team's maintainers for a team, `project.manage` for a project's team.
- The request keeps the `change` (`team.add`, `team.role`, `team.remove`, `project.team`), the `team`, `member` or `project`, and the value it replaces (`before`) and sets (`after`).
- A request on no project is listed for its approvers and requester through any token not limited to a project or app.
- On the last approval the change runs as an `approval_run` job, exactly as shown. A current value other than `before`, while it waits or when it is about to run, cancels the request.

## A repository settings change that waits

- `PUT access/repo-settings` (`set_repo_settings`) turns `delete_branch_on_merge` and `allow_auto_merge` on or off across the organization's repositories. It is a dry run until `apply` is true; the dry run lists each repository's value now and after.
- When `repo_settings` is on and `apply` is true, nothing changes: the call answers `202` with `approval`. The request has no project, so the organization's owners and admins resolve as approvers. Its `snapshot` keeps the `host`, the `org`, the values set and each repository with `before` and `after`.
- The organization's default (`PUT access/repo-settings/default`) is not held: it changes no repository, only what is written on an app's repository when the app is added or imported.
- On the last approval an `approval_run` job writes the repositories listed; one the host refuses is reported in the outcome and the rest still change. A repository that already matches is left out, archived ones are skipped.

## A settings change that waits

- `POST`, `PUT` and `DELETE` on an app's `scopes` and `deploy-targets`, and `PUT …/protection`, follow the app's project's policy. When `app_settings` is on, nothing changes: the call answers `202` with `approval` and `message: "waiting for approval: <id>"`.
- The call is checked first as it would be run: the permission it needs, a production scope's `app.release`, a scope that exists or is new, a target the configuration accepts. A refused change opens no request.
- The request keeps the `change` (`scope.create`, `scope.update`, `scope.delete`, `target.add`, `target.update`, `target.remove`, `protection.set`), the `app`, the scope or target `name`, the value it replaces (`before`: the scope, the target as stored, or `enforce`) and the one it sets (`after`).
- On the last approval an `approval_run` job applies it exactly as shown; a deploy target change takes a new snapshot of the app, and protection turned on queues its `protection` job. A current value other than `before`, while it waits or when it is about to run, cancels the request.
- While `app_settings` is on, no other route changes the deploy targets or branch protection: `PUT apps/{id}/manifest` whose `[deploy]` or `[gitflow.protection]` differs from the stored ones, `POST …/services` whose template rewrites `[deploy]`, `PUT`/`POST …/cloud` (it always writes a deploy target) and `PUT …/deploy-targets/{name}/overlay` (it rewrites the stored target) answer `409` naming the held route to use (a target change with `overlay: true` applies the overlay once approved). A `platform.toml` edit that leaves both alone is saved as before.

- A sync takes the `platform.toml` of the branch the app has checked out into what the platform keeps, except, when that branch is not the default one or the file is a pending edit, its `[deploy]` and `[gitflow.protection]`: those stay as stored, and change through the routes above or once merged into the default branch. A merged file that would change a target or the protection of a scope a [freeze](concept_freezes.md) holds waits for the freeze to lift.

## Deciding

`POST /api/v1/approvals/{id}/approve` and `…/reject` take an optional `note`. `403` when the caller is not one of the request's approvers, or is its requester while another approver exists; `409` when it is no longer pending (an expired or cancelled one says why). A token needs the `write` or `release` scope. A rejection ends the request at once; it is approved once it has `required` approvals. Every decision stays on the request with who, when and the note; the outcome lands in the app's activity as the deployment's `approved` event (who decided last and the note) or `aborted` event (why).

A request is listed (`GET /api/v1/approvals`) for the people who may decide it and for its requester, on projects they reach; anyone else gets `404`. `GET /api/v1/approvals/counts` answers only the list's `counts` (`pending`, `history`, `to_decide`), read as stored without building each request: what the navigation badge reads. A pending request past its time counts in `history` there before the sweep settles it.

## Events and e-mail

Each request records its events — `approval.requested` (when its deploy job opened it), `approval.decided` (approved or rejected), `approval.expiring` (two hours before it expires), `approval.cancelled` (cancelled or expired; `request.status` says which) and `approval.executed` (an approved request ran: once its job applied the change, released or merged, or once every deployment of an approved deploy ended; `execution` carries `outcome` `ok` or `failed`, the `job` and a `detail`) — with a payload naming the organization, project, app, request (id, kind, action, title, status, scope, criticality, version, required, approvals, expiry, reason, link), requester (agent session or not) and approvers. They are stored on the request, and the `approval_notify` job hands each one to the bundled plugins that take events ([apx-notify](https://github.com/actionplatform/apx-notify) posts them to Slack, Discord, Teams or a signed webhook): the envelope plus the event's `id`, one `plugin_event` job per plugin and destination its options route it to, retried with backoff. A plugin's message only links to the request; nothing is decided from it.

With SMTP configured (`AP_SMTP_*`), the worker sends:

- to each approver who may decide, when a request opens (if the policy e-mails approvers): what will run, the release and the version live now, the readiness, the dry run, the expiry, and a link to the request;
- to the same approvers who have not decided, once, two hours before it expires;
- to the requester when it is approved, rejected, expires or is cancelled.

`approval.executed` sends no e-mail. It is also recorded in the organization's [audit trail](concept_access_control.md) as `approval.executed` (the request, its kind, the outcome and the job), and `GET /api/v1/approvals/{id}` lists every event of the request as `events` (`kind`, `at`, the `status` it left, and the `outcome`, `job` and `detail` of a run), which the request page shows as its **Timeline**; the list (`GET /api/v1/approvals`) carries none.

An e-mail only links to the request: approving or rejecting happens on the platform after signing in. The `approval_sweep` job (every five minutes) expires requests past their time, cancels those whose shown state changed and sends the reminders.

See also: [deployments](concept_deployments.md), [access control](concept_access_control.md), [freezes](concept_freezes.md), [API](use_api.md), [MCP](use_mcp.md).
