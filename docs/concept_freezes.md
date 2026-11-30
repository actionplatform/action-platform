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
- a **hotfix** release (shape `hotfix`, cut from a `hotfix/*` branch) passes, with `safety.manual_approval` set and `skip_approval_on_first_deploy` cleared: the deployment waits in `awaiting_approval` until it is promoted;
- a forced deploy passes like any blocked readiness check: `force: true` with a `reason`, which takes `project.manage`.

The check is decided when the deploy is asked for, never stored with the release: a freeze that lifts unblocks the release without a re-check.
