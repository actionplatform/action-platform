# Live: tasks and routines on the web

Contract shared by Action Studio (publisher), the API (`apps/api`) and the web app (`apps/web`). Design mock: [live-mock.html](live-mock.html) with the four screens as images next to it.

## Goal

A signed-in person sees, in the web app and in real time, the tasks and routines running in Action Studio on their team's machines. Studio stays the source of truth and the executor. The platform stores a read model and streams it. What a person sees is decided per project (audience and detail), on the server.

## Flow

```mermaid
flowchart LR
    subgraph studio["Action Studio (a machine)"]
        eng[Task engine and routine runner]
        pub[Live publisher: outbox, batches, redaction]
        eng --> pub
    end
    cli[["action-platform live push --file batch.json"]]
    subgraph api["API: module live"]
        ingest["POST /api/v1/live/events"]
        store[(live_event, live_task, live_routine, live_machine)]
        hub["GET /api/v1/live/stream (SSE)"]
        snap["GET /api/v1/live/tasks, routines, machines"]
        vis[Visibility check on every read]
        ingest --> store
        store --> hub
        store --> snap
        hub --> vis
        snap --> vis
    end
    web["Web: Live section"]
    pub -->|"batch file"| cli
    cli -->|"Bearer token, HTTPS"| ingest
    vis -->|"snapshot, then SSE deltas"| web
```

Studio never holds a token. The CLI (`action-platform`) already holds the credentials per profile, so Studio hands it a batch file.

## Identity of things

| Thing | Id | Notes |
|---|---|---|
| Machine | `machine_id` (UUID, generated once by Studio, stored in its user data) | Shown as a name chosen by the user, defaults to the host name |
| Task | `task_id` (string from Studio, for example `T-12`) | Unique per `(organization, machine_id, task_id)` |
| Routine | `routine_id` (string from Studio, for example `R-3`) | Unique per `(organization, machine_id, routine_id)` |
| Event | `(machine_id, seq)` | `seq` grows by one per machine and never repeats. The server deduplicates on it |
| Person | taken from the token on the server | Never from the payload. This is how "Only me" works |
| Project | resolved on the server from the app's repository URL | Studio sends the app name and the remote URL, not a project id |

## Events

Envelope of one event:

```json
{ "seq": 1041, "type": "task.stage", "at": "2026-12-16T19:48:29Z", "app": { "name": "storefront", "remote": "https://github.com/acme/storefront.git" }, "data": { } }
```

| `type` | `data` | When Studio emits it |
|---|---|---|
| `task.created` | `task_id`, `title`, `source` (`{"kind":"manual"}` or `{"kind":"routine","routine_id":"R-3","run_id":"..."}`), `app_names[]` | A task is created |
| `task.stage` | `task_id`, `stage` (`decide`, `implement`, `issue`, `pull_request`, `review`), `status` (`started`, `done`, `failed`) | A pipeline stage changes |
| `task.log` | `task_id`, `lines[]` of `{ "at", "text" }` | Output arrives. Batched, each line up to 2 KB, secrets masked |
| `task.links` | `task_id`, `issue_url?`, `pull_request_url?` | An issue or pull request is opened |
| `task.finished` | `task_id`, `outcome` (`done`, `failed`, `cancelled`), `summary` | A task ends |
| `routine.upsert` | `routine_id`, `name`, `schedule_label`, `cron`, `state` (`active`, `paused`, `archived`), `autonomy` (`ask`, `safe`, `full`), `app_names[]`, `skill_names[]`, `next_run_at?` | A routine is created, edited, paused, resumed, archived. Also once at startup |
| `routine.run` | `routine_id`, `run_id`, `status` (`started`, `finished`, `skipped`), `task_ids[]`, `reason?` | A run starts, ends or is skipped |
| `machine.heartbeat` | `running_tasks`, `active_routines` | Every 30 seconds while Studio is open |

Never sent: prompts, skill bodies, file contents, environment variables, tokens, absolute paths on the machine.

## API

All under `/api/v1`, the existing gate: role ∩ token scope ∩ reach decides each call, and the web reaches it through the existing rewrite.

### `POST /live/events` (Studio, through the CLI)

Needs a token with scope `write`. Request:

```json
{ "machine": { "id": "6f1c…", "name": "Fernando's MacBook", "os": "darwin", "studio_version": "1.150.0" },
  "events": [ { "seq": 1041, "type": "task.stage", "at": "…", "app": { "name": "storefront", "remote": "…" }, "data": { } } ] }
```

Limits: 500 events and 256 KB per call. A bigger call is `413`. Rate limit per token with the existing `ratelimit`.

Response `200`:

```json
{ "accepted": 38, "duplicates": 2, "rejected": [ { "seq": 1044, "reason": "project_not_found" } ], "last_seq": 1060 }
```

`reason` is one of `project_not_found`, `sharing_off`, `no_permission`, `invalid`. Studio stops sending a project that answered `sharing_off` or `project_not_found` for ten minutes and asks again after that. Events of one call are applied in `seq` order in one transaction. A call that carries only duplicates still answers `200`.

### Reads (web, session or token with scope `read`)

| Route | Returns |
|---|---|
| `GET /live/tasks?project_id&status&source&limit&cursor` | Page of tasks: id, title, status, stage, source, machine, project, elapsed, links, visible detail |
| `GET /live/tasks/{key}` | One task with stages |
| `GET /live/tasks/{key}/logs?after=<line>&limit=` | Log lines after a cursor. returns an empty list with `detail: "status_only"` when the viewer may not see lines |
| `GET /live/routines?project_id` | Routines with state, schedule label, next run, last run, machine, online flag |
| `GET /live/routines/{key}/runs?limit=` | Recent runs |
| `GET /live/machines` | Machines: name, os, version, online flag, last seen, running tasks, active routines |
| `GET /live/stream` | Server-sent events, below |
| `GET /projects/{id}/live/settings` | `{ "enabled": true, "audience": "team", "detail": "logs" }` |
| `PUT /projects/{id}/live/settings` | Same body. Needs `project.manage` |

A machine is **online** when its last heartbeat is under 90 seconds old.

### `GET /live/stream` (SSE)

Query: `project_id` (optional, repeatable). Headers: `Last-Event-ID` for resume. Content type `text/event-stream`, no compression, no buffering, a comment line `: ping` every 15 seconds.

```
id: 98123
event: task.stage
data: {"task_key":"…","stage":"implement","status":"started","at":"…"}
```

Rules:

1. The id is the server's own monotonic cursor, not Studio's `seq`.
2. On connect with `Last-Event-ID`, replay what the viewer may see from that id, up to 1000 events or 10 minutes back. If the gap is larger, send `event: reset` and close. The client then loads the snapshot and reconnects without an id.
3. Every event is checked against the visibility rules for that viewer before it is written to the stream. The check runs again on each event, so a change of settings applies at once to open streams.
4. Event names match the `type` of the table above, plus `machine.online`, `machine.offline`, `reset`.

## Visibility

Stored per project in `live_project_setting(project_id, enabled, audience, detail, updated_by, updated_at)`. Default for a project with no row: `enabled=false`.

| `audience` | Who may see the project's activity |
|---|---|
| `me` | The person whose token published the task, plus owners and admins |
| `team` | Members of the teams that own the project, plus owners and admins |
| `project` | Everyone assigned to the project, plus owners and admins |
| `org` | Every member of the organization |

| `detail` | Effect |
|---|---|
| `status` | Task list, stages, links and results. `task.log` events are dropped and the logs route returns no lines |
| `logs` | Adds log lines, for roles below |

Roles: `owner` and `admin` see everything in every project that shares. Team roles `maintainer`, `deployer` and `developer` see what the audience and detail allow. `viewer` never sees log lines, even with `logs`.

Rules that must hold:

- Evaluated at read time, never copied into the rows. Turning sharing off hides history and closes open streams for that project at once.
- With `enabled=false` the server rejects the project's events with `sharing_off` and stores nothing.
- A caller that may not see a project gets the same answer as if it did not exist.

## Storage

Module `app/modules/live` (see the modules section of `docs/contribute_architecture.md`). Tables owned by the module:

| Table | Columns | Notes |
|---|---|---|
| `live_machine` | `id`, `organization_id`, `person_id`, `machine_id`, `name`, `os`, `studio_version`, `last_seen_at`, `last_seq` | Unique `(organization_id, machine_id)`. `last_seq` makes ingest idempotent |
| `live_task` | `id`, `organization_id`, `project_id`, `app_name`, `machine_id`, `task_id`, `title`, `source_kind`, `routine_key`, `status`, `stage`, `issue_url`, `pull_request_url`, `person_id`, `started_at`, `finished_at`, `summary` | Unique `(organization_id, machine_id, task_id)`. Index `(project_id, status, started_at desc)` |
| `live_task_stage` | `task_id`, `stage`, `status`, `at` | One row per change |
| `live_log_line` | `task_id`, `line_no`, `at`, `text` | Capped at 5000 lines per task, then one `[log truncated]` line |
| `live_routine` | `id`, `organization_id`, `project_id`, `machine_id`, `routine_id`, `name`, `schedule_label`, `cron`, `state`, `autonomy`, `app_names`, `skill_names`, `next_run_at`, `last_run_at` | Unique `(organization_id, machine_id, routine_id)` |
| `live_routine_run` | `routine_id`, `run_id`, `status`, `task_ids`, `reason`, `at` | |
| `live_event` | `id` (monotonic), `organization_id`, `project_id`, `type`, `ref`, `payload`, `at` | Backs the stream replay. Pruned after 10 minutes |
| `live_project_setting` | see Visibility | |

Retention: a job prunes tasks and log lines older than 30 days and `live_event` older than 10 minutes. Log text goes through `SecretMasker` before it is stored, even though Studio masks it first.

## CLI

`action-platform live push --file <path> [--profile <name>] [--json]` reads a batch file shaped like the request body of `POST /live/events`, sends it with the profile's token, prints the response body, and exits `0` on `200`, `3` when the token has no `write` scope, `4` on `413`, `5` on `429` (with `retry_after` in the body), `1` otherwise. It never prints the token.

`action-platform live status [--profile <name>] [--json]` prints whether the account may publish and which projects have sharing on. Studio uses it to show the state of the link.

## Acceptance of the whole feature

1. Turn sharing on for a project in the web app, start a task in Studio, and see it in **Live → Tasks** within 3 seconds, moving through its stages, with log lines when the detail is `logs`.
2. Turn sharing off: the task list for that project empties and an open stream for it ends without error.
3. Set the audience to **Only me**: a second member of the team sees nothing, the owner sees the task.
4. A viewer-role member sees tasks and stages but never log lines.
5. Close Studio: the machine shows **Offline, seen …** within 90 seconds, and its routines show as waiting.
6. Kill the network for two minutes during a task and restore it: no event is lost, none is duplicated.
