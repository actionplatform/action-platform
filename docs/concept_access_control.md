# Access control

Who may do what, in one place: **roles** say what a person can do, **token scopes** say what a token may do on that person's behalf, **reach** says where. A request through `/api/v1` passes only when all three agree; the web app checks the role alone (a browser session has no token).

A person has an **organization role** (`owner`, `admin` or `member`) and, in each team they belong to, a **team role** (`maintainer`, `deployer`, `developer` or `viewer`). Owners and admins run the organization and reach every project; only an owner reaches Connect and the organization settings. A member reaches the projects of the teams they are in, with the role they hold in the team that owns each project.

## Organization roles

| Role | What it is |
|---|---|
| `owner` | every permission: everything an `admin` has, plus `connect.manage` (Connect) and `settings.manage` (Settings, including deleting the organization and the platform's status under Settings → Status), and giving or taking the `owner` role, inviting or removing an owner. At least one per organization; the last one cannot be demoted or removed |
| `admin` | every permission but `connect.manage` and `settings.manage`, on the organization and on every project and app |
| `member` | no organization permission beyond `hub.read`; what a member does on a project comes from their role in the team that owns it |

## Team roles

| Role | Permissions on the team's projects |
|---|---|
| `maintainer` | `project.manage`, `app.release`, `app.configure`, `app.flow`, `app.sync`, `secrets.view`, `secrets.write`, `secrets.delete`, `secrets.token`, `secrets.audit`, `hub.read`, `hub.publish`, `hub.admin`, and `team.manage` on their team |
| `deployer` | `app.release`, `app.configure`, `app.flow`, `app.sync`, `secrets.view`, `secrets.write`, `hub.read`, `hub.publish` |
| `developer` | `app.configure`, `app.flow`, `app.sync`, `secrets.view`, `secrets.write` (scopes of criticality `low` only: see below), `hub.read`, `hub.publish` |
| `viewer` | read only, no secrets; `hub.read` |

## Permissions

| Permission | Grants | Decided by |
|---|---|---|
| `org.manage` | members, invitations, creating, renaming and deleting teams, imports, [service access](concept_service_access.md), approval policies, organization-wide freezes, template sources, the audit trail, reading which accounts a code host reaches (`GET hosts/{id}/access`) | the organization role: `owner`, `admin` |
| `connect.manage` | Connect: add, rotate and remove code hosts and CI hosts, the organization's OAuth apps and GitHub App (with its webhook secrets), plugin options and checks (clouds, pipelines), secret connections | the organization role: `owner` |
| `settings.manage` | Settings: the organization's name, commit identity, time zone, git-flow and change-flow defaults, back-merge mode, AI settings and key, the secrets policy, the platform status, deleting the organization | the organization role: `owner` |
| `team.manage` | a team's members and their team role | the organization role (`owner`, `admin`), or the role in that team (`maintainer`) |
| `project.manage` | create and delete projects, add and remove apps, change an app's code host (`PUT …/host`), install the platform files, turn an app's branch protection off, create and delete scopes and change their criticality | the role on the project: `owner`, `admin`, `maintainer` |
| `app.release` | create releases and deploy them, merge pull requests, commit straight onto a protected branch (`direct` on `POST …/commit`), change the app's CI job, start a CI job that deploys or a run off a work branch | the role on the project: `owner`, `admin`, `maintainer`, `deployer` |
| `app.configure` | edit `platform.toml`, deploy target and services, commit the changes; a deploy target serving a scope of criticality `medium` or above, and the runtime of an app with one, need `app.release`, through the deploy-target and runtime routes as through `PUT …/manifest` (which compares the new `[deploy]` and `[project] runtime` with the platform's), `PUT …/cloud` (whose target serves every scope), `POST …/services` (which saves the clone's `[deploy]`) and `POST …/install` (whose new `platform.toml` is compared with the platform's); `[[scopes]]` in `platform.toml` changes no scope | the role on the project: the above, plus `developer` |
| `app.flow` | start branches, check out, push, open pull requests, publish Action Studio's tasks and routines to [Live](use_api.md#live-visibility) (`POST /live/events`) | the role on the project: the above, plus `developer` |
| `app.sync` | sync the workspace with the source host | the role on the project: the above, plus `developer` |
| `secrets.view` | list and read an app's [secrets](concept_secrets.md) (names, versions, per-scope state; never a value) and its runtime tokens (never the token) | the role on the project: `owner`, `admin`, `maintainer`, `deployer`, `developer` |
| `secrets.write` | create, update and retry an app's secrets; a write reaching a scope of criticality `medium` or above (create: the requested scopes; update: the requested scopes and the ones the secret is on; retry: the scope) also needs `app.release`, so a `developer` writes only to scopes of criticality `low` | the role on the project: `owner`, `admin`, `maintainer`, `deployer`, `developer` |
| `secrets.delete` | delete an app's secrets | the role on the project: `owner`, `admin`, `maintainer` |
| `secrets.token` | issue and revoke the app's runtime tokens | the role on the project: `owner`, `admin`, `maintainer` |
| `secrets.audit` | read the secrets access log | the role on the project: `owner`, `admin`, `maintainer` |
| `hub.read` | find, download and install [Registry](concept_hub.md) items | every role |
| `hub.publish` | create Registry items and publish their versions | `owner`, `admin`, and `maintainer`, `deployer`, `developer` in a team |
| `hub.admin` | yank Registry versions | `owner`, `admin`, and `maintainer` in a team |

`secrets.manage`, the permission these replace, is still accepted for one release: a check naming it holds only when all five are held. No API token reads a secret value; only a runtime token does, through the runtime endpoint.

Reading (lists, detail, logs, jobs, briefs) needs no permission, only a role on the project: `viewer` and above in the owning team, or `owner` / `admin`.

## The permission registry

Every permission is declared once, in `REGISTRY` in `action_platform/core/access.py`: its id (`<domain>.<action>`), its domain (`organization`, `settings`, `connect`, `team`, `project`, `app`, `secrets`, `hub`), a title, a description of what it allows and what it does not, and a risk level (`low`, `medium`, `high`, `critical`). Roles (`GRANTS`) and token scopes (`SCOPE_PERMISSIONS`) are sets over it; importing the module fails when one names a permission the registry lacks, and a test fails when an API route or a web page checks one. A new service adds its domain to `DOMAINS`, its permissions to `REGISTRY` and grants them in `GRANTS` and `SCOPE_PERMISSIONS`: nothing else lists them. `GET /api/v1/access` serves the registry (`domains`, and each permission's `domain`, `title`, `description` and `risk`).

The token's `admin` scope carries `connect.manage` and `settings.manage` too; they still need the `owner` role.

In the web app, Team → Members → **Roles and permissions** lists the registry grouped by domain; opening a permission shows its title, full description, service, risk and the roles that hold it. Connect and Settings show only to a caller holding `connect.manage` and `settings.manage`: anyone else opening them by URL is sent to the dashboard, and a member or admin leaves the organization from Team → Members.

The rules are code in the library (`action_platform/core/access.py`), applied by the API in front of every call, which answers 403 naming the missing permission. The web app holds no copy: it reads the table from the API (`GET /api/v1/access`) to hide or disable what the role lacks.

## Projects and who sees them

A project is owned by at most one team (`project.team_id`). The role on a project is:

- `owner` or `admin`: for every project of the organization, owned by a team or not;
- a member: their role in the team that owns the project;
- a member whose teams do not own it, or a project with no team: no role at all.

A project the caller has no role on **does not exist for them**: every route answers `404`, never `403`, so a name does not leak. `403` is for a project the caller reaches when their role (or the token) lacks the permission. This covers lists (`GET /projects`, `GET /apps`, `GET /projects/{id}/apps`, cross-organization listings, `GET /teams`' project lists), detail, releases, CI, security, adoption, AI tasks and fix runs, briefs and prompts, and the dashboard counts and events.

- **A project without a team** is seen only by owners and admins until one is assigned.
- **A member without a team** sees no project; they stay in the organization and see its teams and members.
- **E-mail addresses** in the member and team listings are shown to owners and admins, to the member themself, and to the maintainers of a team the member is in; everyone else sees names and roles only.

Jobs and their logs follow the project of the job's app (or project): the job exists for whoever reaches that project. A job about neither, or about a project already deleted, exists for owners, admins and whoever queued it. A job of no organization (the scheduled sweeps: `protection_sweep`, `retention_sweep`, `sync_sweep`…) works across every organization at once and its result and log cannot be split per organization, so it exists for no one: every caller gets `404` for it and its logs. The jobs a sweep queues for an app belong to that app's organization and follow the rule above.

## Per-organization configuration

Nothing an organization configures reaches another. Its OAuth apps (one per provider: GitHub, GitLab, Bitbucket, Sentry) and its GitHub App — client id and secret, the app id, private key and webhook secret kept from the manifest — are stored with the organization, read and changed only by its owners and admins (`org.manage`), and used only for its own hosts, connections, token refreshes, login invitations and branch protection. A GitHub App delivery reaches only the organizations whose stored secret signed it. An organization with no app of its own falls back to the one the deployment sets in the environment (`GITHUB_CLIENT_ID`…), which no organization can read or change.

Migration `0061` moved the platform-wide apps there: each was copied to every organization that used it — one with a code host or a service connection of that provider, or a pending login invitation on it — or, when none did, to the oldest organization. Copies of one GitHub App keep sharing that app on GitHub, and its webhook secret: none of them may rotate it (`409`) until the organization creates an app of its own.

## Who manages what

| Action | Who |
|---|---|
| create, rename and delete teams | `org.manage`: owner, admin |
| add, remove and change the role of a team's members | `team.manage`: owner, admin, or a `maintainer` of that team; the token needs the `admin` scope and must not be limited to a project or app |
| members, invitations, `PATCH members/{user}` (organization role), removing a member | `org.manage`: owner, admin (only an owner gives, takes or removes `owner`) |
| leave the organization (`POST /organization/leave`): their team seats in it go too, and their tokens stop reaching it since roles are read on every request | the member themself, any role, except the last owner; a token must be able to write and not be limited to a project or app |
| create a project | `project.manage`; see below |
| give a project to another team | `project.manage` on the project and, on the target team, a maintainer (an owner or admin may pick any team); clearing the team takes `org.manage` |
| delete a project, add and remove apps | `project.manage` on the project |
| tear down a scope's stacks (`POST …/scopes/{name}/destroy`, what `action-platform deployments destroy` asks on a [linked project](use_cli.md#on-a-linked-project)), or an app's with **Delete stacks** | `project.manage` and `app.release` on the project: owner, admin, maintainer; a token needs the `release` and `admin` scopes |
| create, change, switch on/off and delete an organization-wide [freeze](concept_freezes.md) | `org.manage`: owner, admin |
| set the organization's time zone and every other organization setting, delete the organization | `settings.manage`: owner |
| code hosts, CI hosts, OAuth apps, the GitHub App, plugin options, secret connections | `connect.manage`: owner |
| the same for a project's freeze | `project.manage` on the project |
| save the organization's [approval policy](concept_approvals.md) | `org.manage`: owner, admin |
| save or drop a project's approval policy, which can only harden the organization's | `project.manage` on the project |
| approve or reject an approval request | the approvers its policy resolved to when it opened, with a token that may write — see below |

**Creating a project** (`POST /projects`, `team_id`): an owner or admin picks any team or none; a member must name the team that owns it and be its maintainer (`422` without a team, `403` when not a maintainer there). A token limited to one project or app cannot create or reassign projects.

**Inviting.** `POST /invitations {email, role, teams: [{team_id, role}]}`: `role` is `owner`, `admin` or `member`; a `member` needs at least one team and a role in each (`400` otherwise, `404` for an unknown team). Accepting makes the person a member with that organization role and seats them in each team with the role named. A team role sent as `role` (older clients), with or without `team_ids`, becomes a `member` invitation with that role in `team_ids`, or in the General team. Likewise adding an account with a team role (`users create --role`, `POST /api/auth/members`, imports) seats a `member` in General with that role. `POST /api/auth/members` seats only a new account: for an e-mail that already has an account it creates an invitation with that role (a `member` or a team role in General), emails it when SMTP is set up, and answers `201` with `existed: true` and the `invitation` row; the person joins only by accepting it. A new account answers `existed: false` and `invitation: null`. An organization import does the same: a person who already has an account but is not in the organization gets an invitation (emailed when SMTP is set up) instead of a seat, and importing again reuses the pending invitation. Only an owner seats an `owner` that way, as with an invitation. Only a pending invitation can be canceled; an accepted or canceled one answers `409`. An invitation holds only while whoever sent it may still issue it: when the inviter has left the organization, or no longer holds `org.manage` (or the `owner` role, for an owner invitation), accepting it, signing up with it or signing in with Google on it is refused with *this invitation is no longer valid*, and the person needs a new one. The check is made when the invitation is used, so it follows any change to the inviter's role. Inviting the same address again, or resending the invitation, issues it again under whoever does it, which revives one whose inviter lost the power.

**Setting roles.** `PATCH /members/{user}` takes only `owner`, `admin` or `member`; a team role is set on the team: `PUT /teams/{team}/members/{user} {role}`. `POST /teams/{team}/members {user_id, role}` takes `role` (default `developer`) and gives a member already in the team the new role.

## Approvals

Who approves is not a permission of a role: it is what the action's [approval policy](concept_approvals.md) resolves to on the project.

- On a project owned by a team: the members of that team holding the roles the policy names (`maintainer`, `deployer`, `developer`; never `viewer`) and the members it names. Owners and admins do not approve such a project unless they are in its team.
- On a project with no team: the organization's owners and admins (escalation).
- A role nobody holds adds nobody and does not escalate; the request stays blocked until it expires.
- The requester cannot approve their own request while another approver exists; as the only approver they can. A request made with a token (MCP, CLI) is the request of the person who owns the token.
- `promote` on a deployment waiting for its approval request decides that request with these rules, even for someone holding `app.release`.
- A token deciding a request needs the `write` or `release` scope; a read-only token cannot.

The approvals list (`GET /api/v1/approvals`) shows a request to its approvers and its requester on projects they reach; anyone else gets `404`. The policies are read by every member (a project's only by whoever reaches the project).

## Audit events

An organization keeps a record of the changes to its people, its teams and its default branch protection, each with who made it, to whom or what, and when:

| Event | Recorded when |
|---|---|
| `invitation.created` | an invitation is sent (`POST /invitations`, `POST /api/auth/members` for an e-mail that already has an account, or an organization import), with its organization role and teams; one sent by an import names the code-host organization in `imported_from` and lists the teams the import gave it |
| `invitation.accepted` | the invited person joins, by e-mail or by proving a code-host login; the actor is that person |
| `invitation.cancelled` | a pending invitation is cancelled |
| `organization.imported` | an organization import ends, with its outcome: the counts it brought, or why it failed |
| `member.added` | someone becomes a member without an invitation: an account created with a password (`POST /api/auth/members` for a new e-mail); with their organization role, team seats and e-mail, and `imported_from` for an import |
| `member.role_changed` | a member's organization role changes (`PATCH /members/{user}`), with the role before and after |
| `member.removed` | a member is removed (`DELETE /members/{user}`, or offboarded through [service access](concept_service_access.md)), with their role and e-mail |
| `member.left` | a member leaves on their own |
| `team.updated` | a team is renamed or its description changes (`PUT /teams/{team}`), with its name before and after |
| `team.deleted` | a team is deleted (`DELETE /teams/{team}`); refused with `409`, naming them, while the team still owns projects |
| `team.member_added`, `team.member_removed`, `team.member_role_changed` | someone joins a team, leaves it or takes another role in it, with the role before and after; a change held for a [`team_membership` approval](concept_approvals.md) is recorded when it runs, as the requester's, marked approved with the request's id; a seat an import gives carries `imported_from` |
| `protection.default_changed` | the organization's default branch protection is turned on or off |
| `approval.executed` | an approved [request](concept_approvals.md) ran, with the request, its kind, the outcome (`ok` or `failed`) and the job; the actor is the requester |
| `runtime_token.new_address` | a [runtime token](concept_secrets.md#runtime-token-threat-model) is read from an address it was never read from, with the token, app, scope, address and whether it was the first use; no actor |

Invitation links and tokens are never stored in an event; e-mail addresses are. Only `org.manage` reads them — owners and admins, with a token that is not limited to a project or app: `GET /api/v1/audit-events?page=&per=` (newest first), and **Organization changes** under the organization's Activity. Maintainers, deployers, developers, viewers and members without a team get `403` and do not see the table; another organization's events are never listed. They are deleted with the organization.

## Token scopes

A token's scope is unrelated to a deploy [scope](concept_scopes.md). It is chosen when a device code is approved — `action-platform login` asks for every scope unless `--scope` narrows it; the page pre-selects what the roles allow — and stored on the token.

| Scope | Unlocks |
|---|---|
| `read` | always present: list projects, apps, releases, branches, activity; `secrets.view`, `hub.read` |
| `write` | `app.configure`, `app.flow`, `app.sync`, `hub.publish`, `secrets.write` (scopes of criticality `low` only, unless the token also carries `release`) |
| `release` | `app.release`, `secrets.write`, `secrets.delete`, `secrets.token`, `secrets.audit` |
| `admin` | `project.manage`, `team.manage`, `org.manage`, `hub.admin`, every `secrets.*` |

A scope never widens a role: a `developer` with a `release` token still cannot release, an `owner` with a `read` token can only look. On a project the effective permissions are the role on the project ∩ the token's scope ∩ the token's project or app. The scopes a token may carry are the union over the organization role and every team role the person holds, in the chosen organization (a `maintainer` of any team can grant `admin`); the approval page offers only those, and `POST /api/v1/tokens` clamps the request the same way. With every organization chosen, a scope is offered only when each organization's roles can grant it.

## Reach

Also chosen at approval.

| Reach | Effect on `/api/v1` |
|---|---|
| one organization | every call acts there; the role is that organization's |
| **all organizations** | the role is checked in the organization each call touches — the app's own for app routes, `X-Organization: <id or slug>` for organization-level routes (`?organization=` on `GET teams`, `members` and `projects` still works, deprecated); `GET /apps` and `GET /projects` answer across all of them |
| one project | only that project's apps are visible, and only a project the person reaches can be picked; the token cannot add apps, create or reassign projects, or manage the organization or a team |
| one app | only that app |

## Tokens

`action-platform login` mints a signed token carrying user, organization, scope and reach. Valid 90 days, 30 with the `admin` scope; revoking it on the Sessions page invalidates it on the next request. The platform records which program used it — the MCP server reports its client (Claude Code, Codex, Cursor…) on every call.

**Connected apps** (key icon next to your name) lists your tokens across organizations with scope, reach and the programs using them, plus your browser sessions; both can be revoked there. The rules on this page are applied by the API when it approves a device, issues a token or verifies one — the web app only displays them.

## Identity tokens

`POST /api/v1/identity/token` (what `action-platform deployments create` hands to a cloud) needs `app.release`: on the project when the request names one, otherwise on at least one project the caller reaches (an organization-level `app.release`, held by owners and admins, also counts). A project the caller does not reach answers `404`.

## Migration

Migration `0049` moved an existing organization to this model:

- owners and admins stay owner and admin; their existing team memberships stay (as `maintainer`) and they are added to no team;
- every other member's current organization role (`deployer`, `developer`, `viewer`; the older `member` meant `developer`; anything unknown meant read-only, so `viewer`) became their team role in each team they already belonged to, and only those; their organization role became `member`;
- an organization where a project had no team, or a non-admin member was in no team, got a **General** team (slug `general`, reused when it already exists); teamless projects went to it and each non-admin member in no team joined it with their current role;
- pending invitations of non-admins became `member` invitations carrying the invited role in the teams they already named, or in General when they named none; owner and admin invitations stayed as they were; `invitation.team_ids` became `invitation.teams`, `{team_id: role}`;
- downgrading restores the organization role from the highest team role (`maintainer` becomes `deployer`, the closest role that did not manage the organization).

## Commit identity

Commits the platform makes (releases, configuration changes) use the organization's commit identity — Settings → **General** (commit identity), default `Action Platform <cloud@actionplatform.io>` — sent with every request that may commit. The API's `AP_GIT_AUTHOR_*` apply only when nothing arrives.

See also: [service access](concept_service_access.md) for access on the services a team uses (code host, CI, error tracking), [web app](use_web.md) for the screens, [CLI](use_cli.md) for `login`, [MCP](use_mcp.md) for `organizations_whoami` and the organization tools, [architecture](contribute_architecture.md) for how credentials travel.
