"""The words the platform's tools and docs use, defined once."""

from __future__ import annotations

TERMS: dict[str, str] = {
    "token scope": "What a login token may do: `read`, `write`, `release` or `admin`. `whoami` shows it. Not the same as a deploy scope.",
    "deploy scope": "A named destination of an app (`staging`, `prod`) with a kind and a criticality. A deploy always ships a release to a deploy scope.",
    "criticality": "How much a deploy scope is protected: `test`, `low`, `medium`, `high` or `critical`. `test` and `low` take release candidates; `medium` and above take stable and hotfix releases only.",
    "stage": "The name of the deploy scope a tool takes as `stage`, such as `prod`.",
    "release": "A tagged version of an app: `vX.Y.Z`, or `vX.Y.Z-rc.N` off the main branch. A deploy ships a release, never untagged code.",
    "candidate": "A release `-rc.N` cut from a branch other than `main` or `master`. It stops at `low` criticality.",
    "hotfix": "A release cut from a `hotfix/*` branch; it may go to any deploy scope.",
    "readiness": "Whether a release can reach a deploy scope: configuration, manifests, credentials, permissions and the state of the destination. Nothing is built.",
    "agent session": "One coding agent's run on one app, opened by the person driving it with `agent_sessions_create` and closed with `agent_sessions_close` (`done`, `cancelled` or `failed`). It is `running` or `waiting` while open. Pass its id as `session_id` so the team sees what the agent did.",
    "proposed context entry": "A context entry an agent session left with its closing summary. It is not in the app's context until a person saves it with `context_save`, edited or not, or drops it with `context_discard`.",
    "event stream": "`GET /api/v1/events/stream`: Server-Sent Events for sessions, pull requests, CI runs, deployments and approvals on what the token reaches. Resume with `Last-Event-ID`.",
    "app": "One git repository the platform manages.",
    "project": "A group of apps owned by a team.",
    "team": "A group of organization members, each with a team role: `maintainer`, `deployer`, `developer` or `viewer`.",
    "organization role": "`owner`, `admin` or `member`. A member reaches only the projects of their teams.",
    "freeze": "A window in which changes to a destination are refused. A tool answers `frozen` and names it.",
    "approval": "A request the policy holds until the people it resolves to decide it. A tool answers `waiting for approval: <id>`.",
    "hub": "The skills, plugins and assets an organization publishes, as versioned items with a quality score and the targets they declare. The dashboard labels it Registry. `hub_publish` and `hub_install` default to a dry run.",
    "secret": "A named value of an app applied to one or several deploy scopes, kept in the organization's default secret backend. The platform keeps its name, version and per-scope state (`pending`, `applied`, `failed`); no tool returns the value.",
    "dry run": "A call that checks and reports without changing anything. `releases_create`, `deployments_create`, `pull_requests_merge` and other writes default to one.",
    "profile": "One platform and token a server can act on; with several, every tool takes `profile`.",
}


def render() -> str:
    lines = ["# Glossary", ""]

    for term in sorted(TERMS):
        lines.append(f"- **{term}**: {TERMS[term]}")

    return "\n".join(lines) + "\n"
