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

## Who may do what

| Action | Needs |
|---|---|
| list and read the sessions of an app | read access to the app (any role, a `read` token) |
| open a session | `app.flow` (developer or higher, a `write` token) |
| change or close a session | `app.flow`, and being the person who opened it, or maintainer or higher |

The session's actor is the person of the token that opened it. A token limited to one app sees and opens sessions on that app only.

## Closing

Close a session with its final status and, optionally, a short Markdown `summary` (at most 8 KB): the decisions and pitfalls worth keeping.

## Surfaces

| | |
|---|---|
| API | `GET\|POST /api/v1/projects/{id}/apps/{id}/agent-sessions`, `GET\|PATCH …/agent-sessions/{id}`, `POST …/agent-sessions/{id}/close` ([API](use_api.md)) |
| CLI | `action-platform agent-sessions list\|get\|create\|update\|close` ([CLI](use_cli.md)) |
| MCP | `agent_sessions_list`, `agent_sessions_get`, `agent_sessions_create`, `agent_sessions_update`, `agent_sessions_close` ([MCP](use_mcp.md)) |
