# Agent sessions

Developers run coding agents (Claude Code, Codex, Gemini CLI, GitHub Copilot) on their own machines. An agent session tells the platform that one of them is working on an app: which agent and model, which issue and branch, and who drives it. The team sees who works on what, and two agents do not take the same issue.

The platform does not run the agents. They keep running on the developer's machine; the session only records their work.

## Lifecycle

| Status | Means |
|---|---|
| `running` | the agent is working; every session starts here |
| `waiting` | the agent waits for its person (a question, a review) |
| `done` | the work ended as planned |
| `cancelled` | the person stopped it |
| `failed` | the agent could not finish |

`running` and `waiting` are open; `done`, `cancelled` and `failed` are closed. A closed session cannot change or close again (`409`).

A `running` session with no activity for 10 minutes closes by itself as `done`, with the summary and a timeline note `closed automatically after 10 minutes without activity`. Any change or recorded event counts as activity and restarts the 10 minutes; `waiting` sessions and closed ones are left alone. A worker job checks every minute, and every read of the sessions applies the same rule.

## Who may do what

| Action | Needs |
|---|---|
| list and read the sessions of an app | read access to the app (any role, a `read` token), and what the project's visibility setting allows |
| change who sees the project's sessions | `project.manage` (maintainer or higher) |
| open a session | `app.flow` (developer or higher, a `write` token) |
| change or close a session | `app.flow`, and being the person who opened it, or maintainer or higher |

## Visibility

Each project sets who sees its sessions, in Settings, with `action-platform agent-sessions visibility --set` or `agent_sessions_limit`: `project` (the default) shows them to everyone who sees the project, `maintainers` to `project.manage` only, `owner` to the person who opened each session plus maintainers. The list leaves out what the caller may not see; a hidden session and its timeline answer `404`. The app's activity feed follows the same setting.

The session's actor is the person of the token that opened it. A token limited to one app sees and opens sessions on that app only.

## Events

A session keeps a timeline. The git-flow calls that name it with `session_id` join it once they succeed, or once their job is queued:

| Event | From |
|---|---|
| `branch_created` | `branches_start`, `POST …/branches` |
| `commit` | `branches_commit`, `POST …/commit` |
| `push` | `branches_push`, `action-platform branches push`, `POST …/push` (queued job) |
| `pull_request_opened` | `pull_requests_open`, `POST …/pull-request` |
| `pull_request_merged` | `pull_requests_merge` with `dry_run=false`, `POST …/merge` (queued job) |
| `issue_created` | `branches_issue`, `action-platform branches issue`, `POST …/issues` |
| `ci_run`, `test_result`, `note`, `milestone`, `review`, `decision`, `blocker` | recorded by the client: `agent_sessions_record`, `POST …/agent-sessions/{id}/events` |

A call that names no session joins the caller's own newest open session on that app, when there is one: the CLI, the MCP tools and the API need no `session_id`. Pass an empty `session_id` to opt a call out. When the lookup or the recording fails, the call still succeeds. A call naming a session of another app answers `404`, a closed session `409`, someone else's session without the maintainer role `403`; the call does not run. A dry run records nothing. The CLI takes `--session` or `AP_SESSION_ID`.

The app's activity feed (`GET …/activity`) carries the sessions (`kind: session`, opened and closed) and their events (`kind: session_event`); `?kind=session` keeps only those.

## Opening and closing on their own

The hook commands open a session when a coding agent starts and close it when the run ends, so the flow calls above attach to it without anyone passing an id. Every command exits 0 and stays silent when the platform is unreachable, you are logged out, or the repository is not an app.

```json
{
  "hooks": {
    "SessionStart": [{"hooks": [{"type": "command", "command": "action-platform agent-sessions hook start"}]}],
    "SessionEnd": [{"hooks": [{"type": "command", "command": "action-platform agent-sessions hook stop"}]}]
  }
}
```

Put it in `.claude/settings.json` (shared) or `.claude/settings.local.json` (yours). `hook start` reads the hook's JSON on stdin, opens a session with provider `claude-code`, the checked-out branch, the issue number taken from a `<kind>/<issue>` branch and the model, and a title made from the issue and the branch; a second start for the same run opens nothing. `hook stop [--status done|cancelled|failed]` closes it as `done`. Use `SessionEnd` to close: `Stop` fires after every reply and would close the session after the first answer.

The hooks install themselves. The Claude Code plugin ships them in its own `hooks/hooks.json`, so installing or updating the plugin turns them on without touching your settings. Without the plugin, the first CLI command run after a new version (other than `agent-sessions`, `mcp` and `logout`), while you are logged in and `~/.claude` (or `$CLAUDE_CONFIG_DIR`) exists, merges the two entries above into `~/.claude/settings.json` (or `$CLAUDE_CONFIG_DIR/settings.json`) and prints one line saying so. It adds only its own entries, keeps every other hook in place and in order, saves the previous file as `settings.json.ap-backup`, leaves a file that is not valid JSON alone, does nothing when the entries are already there, and never makes the command fail. The version it last ran for is kept in `~/.action-platform/agent-hooks.json`. Each hook has a 10-second timeout and exits 0 offline. Two hooks for the same run (plugin and settings) still open one session.

To opt out, run `action-platform agent-sessions hook uninstall`: it removes only our entries and records the opt-out, so later upgrades add nothing and `hook start` opens no session, also from the plugin's hooks. `AP_NO_AGENT_HOOKS=1` does the same for as long as it is set. `hook install` adds them back and clears the opt-out; `hook status` shows whether they are installed, come with the plugin, or are opted out. The hooks send only what `hook start` and `hook stop` send above.

## Clients without hooks

The hooks are Claude Code's. Codex, Cursor, Gemini CLI and any other client open and close the session themselves, once per piece of work:

1. At the start, `agent_sessions_create` (MCP) or `action-platform agent-sessions create --provider codex --title T [--issue n] [--branch b]`. Keep the id it answers.
2. While working, pass the id as `session_id` to `branches_start`, `branches_commit`, `branches_push`, `branches_issue`, `pull_requests_open` and `pull_requests_merge`, or as `--session` (or `AP_SESSION_ID`) to `push`, `issue` and `merge` in the CLI. Without it a call still joins your newest open session on the app, so the id matters when you keep several sessions open on one app.
3. At the end, `agent_sessions_close` or `action-platform agent-sessions close <id> --status done`.

The MCP server's instructions tell an agent the same. A session opened by hand is joined whatever the hooks do, also when you opted out of them.

## Closing

Close a session with its final status and, optionally, a short Markdown `summary` (at most 8 KB): the decisions and pitfalls worth keeping. The summary becomes a proposed context entry of the app (`proposal_id` in the answer), not a saved one: it is not in the context list, search or prompts. A person with `app.configure` saves it, with edits, or discards it (`context proposals|save|discard`, `context_proposals`, `context_save`, `context_discard`, or the app's Context page). Nothing reaches the app's context without that step, and the saved context stays what a new session reads before it starts.

## When the app is removed

Removing an app keeps its sessions and their events: `app_id` stays on them, and they answer `app_removed: true`. The app's routes still read, record on and close them, and so do the organization's (`GET|POST /api/v1/agent-sessions/{id}`, `…/events`, `…/close`), which list them beside the sessions of no app. The MCP tools (`agent_sessions_get`, `agent_sessions_record`, `agent_sessions_close`, `agent_sessions_events`) fall back to the organization's routes when the app is gone. Closing one with a summary proposes no context entry, since the app has none. The removal preview (`apps_remove` dry run, `GET …/removal`) counts the open sessions in `open_sessions` and warns about them.

## Event stream

`GET /api/v1/events/stream` sends the organization's changes as Server-Sent Events, so an editor or the web follows them without polling: sessions created, updated and closed, and pull requests, CI runs, deployments and approvals created or changed. A subscriber receives only the events on the projects and apps its token reaches, nothing for an app it cannot see. Every event has an id: reconnect with `Last-Event-ID` and the stream replays what came after it.

## Surfaces

| | |
|---|---|
| API | `GET\|POST /api/v1/projects/{id}/apps/{id}/agent-sessions`, `GET\|PATCH …/agent-sessions/{id}`, `POST …/agent-sessions/{id}/close`, `GET\|POST …/agent-sessions/{id}/events` ([API](use_api.md)) |
| Event stream | `GET /api/v1/events/stream` with `Last-Event-ID` ([API](use_api.md)) |
| CLI | `action-platform agent-sessions list\|get\|create\|update\|close\|events\|record\|hook start\|hook stop\|hook install\|hook uninstall\|hook status` ([CLI](use_cli.md)) |
| MCP | `agent_sessions_list`, `agent_sessions_get`, `agent_sessions_create`, `agent_sessions_update`, `agent_sessions_close`, `agent_sessions_events`, `agent_sessions_record` ([MCP](use_mcp.md)) |
