# Freezes

A **freeze** is a window during which production deploys are held: "no deploys this weekend", "nothing between 21 Dec and 4 Jan". While one is on, a deploy to a scope it covers fails the `scope.freeze` [readiness check](concept_deployments.md#readiness).

## What a freeze holds

| Field | Meaning |
|---|---|
| `name` | what people see on the calendar and in the refusal |
| `starts_at`, `ends_at` | wall-clock times in the organization's time zone; `ends_at` is after `starts_at` |
| `repeat` | `none` (once) or `weekly`: the same window every seven days from the first, never before it; a weekly window lasts at most seven days |
| `criticalities` | the [scope criticalities](concept_scopes.md) it holds, at least one |
| `app_ids` | the apps it holds; none means every app it reaches |
| `project_id` | the one project it reaches; none means every project of the organization |
| `enabled` | the on/off switch; a freeze switched off holds nothing |

A weekly window crosses midnight and weekends as written: Friday 18:00 → Monday 08:00 holds from Friday evening to Monday morning every week. Times are read in the organization's time zone (`UTC` until one is set), so a window keeps its wall-clock hours across daylight-saving changes.

## A deploy during a freeze

`POST apps/{id}/deploy` asks, before anything is queued, which enabled freezes reach the app's project, hold the scope's criticality and the app, and are on at that moment. When one is:

- the deploy (a dry run too) answers `409` with code `frozen`: `scope.freeze: <names> hold deploys to <scope> until <when> (<zone>)`;
- a **hotfix** release (shape `hotfix`, cut from a `hotfix/*` branch) passes and opens an [approval request](concept_approvals.md) from the deploy policy of the scope's criticality, even when that row is off: the deployment waits in `awaiting_approval` until the policy's approvers approve it. The release's shape is the trigger, not a flag: no other release asks for an approval during a freeze. The deploy (`dry_run: false`) names a `reason` (`400` without one), kept on the request as `snapshot.reason` and shown to the approvers, in their e-mail too;
- a forced deploy does not pass: `force: true` answers the same `409` (code `frozen`) for every role; only a hotfix release gets through a freeze.

The deploy job checks the freeze again when it runs, whatever queued it — a deploy asked for before the freeze began, a change run in automatic mode, a name migration: while a freeze holds the scope it ships nothing and fails with the `scope.freeze` detail; a hotfix release passes and waits for its approval. A pending deploy request whose scope a freeze now holds, for a release that is no hotfix, is cancelled (its deployment is aborted): ask again once the freeze lifts.

The check is decided when it is read, never stored with the release: a freeze that lifts unblocks the release without a re-check. The readiness of a release (`GET …/releases/{tag}/readiness`) adds the `scope.freeze` check to each checked scope a freeze holds now, blocking (the scope reads **Blocked**, and the deploy form offers no *Deploy anyway*), or as a warning for a hotfix release.

## A scope stays held

While a freeze holds a scope, the scope cannot leave it: `PUT …/scopes/{name}` with a criticality no freeze on now holds, and `DELETE …/scopes/{name}`, answer `409` (code `frozen`) for every role, and an approved [app settings](concept_approvals.md) request that would do it runs nothing. A criticality the freeze also holds, and every other scope, change as usual. What the scope runs is not torn down either: `POST …/scopes/{name}/destroy` (since API 0.83.0) answers `409` (code `frozen`) for every role, and a `destroy_scope` job queued before the freeze began checks it again when it runs and tears nothing down.

Its deploy targets stay as they are too: a target that serves a held scope, before or after the change, cannot be repointed to other scopes, edited, removed or have its overlay applied, and no new target can start serving a held scope. These routes answer `409` (code `frozen`, the freeze's `scope.freeze` detail) for every role:

- `POST …/deploy-targets`, `PUT …/deploy-targets/{name}`, `DELETE …/deploy-targets/{name}`, `PUT …/deploy-targets/{name}/overlay`;
- `PUT apps/{id}/manifest` whose `[deploy]` adds, removes or edits a target serving a held scope;
- `PUT`/`POST apps/{id}/cloud` (it writes a target serving every scope) and `POST apps/{id}/services` when its template rewrites such a target;
- an approved [app settings](concept_approvals.md) request that would do it runs nothing, and a held scope opens no request.

A target that serves only scopes no freeze holds changes as usual. A target with no `stages` serves every scope, so it is held as soon as any of the app's scopes is. A `platform.toml` merged into the default branch is held the same way on sync: while its `[deploy]` would add, remove or edit a target serving a held scope, or its `[gitflow.protection]` differs while any of the app's scopes is held, the sync keeps the stored targets and protection, records the file's as held (`held` on `GET …/deploy-targets`: the scopes, the targets and the protection waiting), and adopts them on the first sync after the freeze lifts. The rest of the file, `[project] runtime` included, is adopted at once. A file reverted before the freeze lifts clears the held change.

## Request approval

Where the web shows a freeze, it offers the way through it, to people who may deploy (`app.release`):

- the deploy page: for a hotfix release a freeze holds, the primary action is **Request approval**, with a required reason; it opens the request and goes to `/approvals/<id>`. When nobody resolves as an approver of the scope's deploy row (an empty role, no approver selected), the action is off and says so, since such a request would stay blocked until it expires. For any other release the page says only a hotfix release can ask;
- a release's readiness: a scope the freeze holds for a hotfix release links **Request approval** to the deploy page with the release and the scope picked;
- the app Overview, **Readiness**: a freeze that is on now reads **On now**, says which scopes are held and links **Request approval** to the deploy page.

The MCP `deployments_create` and `deployments_rollback` tools (the old `deploy` and `rollback` names too) take `reason`; their `409` (code `frozen`) names the same path. The CLI's `deployments create` and `deployments rollback` (`--reason`) and the local MCP server's `deployments_create` and `deployments_rollback` obey the freeze too on a [linked project](use_cli.md#on-a-linked-project): they run on the platform, so a freeze refuses them and a hotfix with a reason prints `waiting for approval: <id>`. `action-platform deployments destroy` (since 0.68.0) asks the platform on a linked project, so a freeze refuses it too. An unlinked project (not logged in, or its git remote no app on the platform) deploys and tears down locally, with no freeze.

## Who manages freezes

| Freeze | Read | Create, change, switch, delete |
|---|---|---|
| organization-wide (`project_id` empty) | every member of the organization | `org.manage`: owner, admin |
| one project's | whoever reaches the project (`404` for anyone else) | `project.manage` on that project: owner, admin, the owning team's maintainer |

The organization's time zone (`GET`/`PUT /api/v1/settings/timezone`) takes `org.manage` to change; changing it keeps every freeze at its wall-clock hours.

## The calendar

`GET /api/v1/calendar?month=YYYY-MM&app=<id>` is a month, Monday first, in the organization's time zone, over the projects the caller reaches:

- **deploys**: per day and app, how many deployments shipped (`success`, `verified`, `unverified`) to a production scope — criticality `high` or `critical`, or a stage named `prod` or `production` the app keeps no scope for — and the last version, from the deployment records;
- **freezes**: the bands of each enabled freeze on each day: `starts` (`from 18:00`), `ends` (`until 08:00`), or neither (`all day`); with `app`, only the freezes that would hold that app;
- **held**: how many of the day's deploys an enabled freeze would have held, by the scope's criticality and the app, at the moment each one started.

The API shapes are in [API](use_api.md); the page is [Calendar](use_web.md#calendar).
