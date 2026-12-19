"""Builds the MCP server and runs it over the chosen transport."""

from __future__ import annotations

import argparse
import asyncio
import os
from typing import Any

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from pydantic import ValidationError

from action_platform import __version__
from action_platform.bootstrap import bootstrap
from action_platform.core.exception import ActionPlatformError
from action_platform.mcp import annotations, catalog, next_steps, prompts
from action_platform.mcp.profiles import ProfiledRemote, ProfiledServer, Profiles, names
from action_platform.mcp.tools import (
    admin as admin_tools,
    ci,
    feedback,
    flow,
    lifecycle,
    matrix,
    next_actions,
    project,
    remote as remote_tools,
)
from action_platform.mcp.tools.remote.since import outdated
from action_platform.plugins import registry
from action_platform.remote.client import Remote
from action_platform.runtime.console import utf8

INSTRUCTIONS = """Scaffold, deploy and operate projects on the Action Platform.

Start with templates_list to learn the project types, stacks, templates,
clouds and services that exist; pass `source` (url[@ref]) to read a custom
templates repository instead of the official one. projects_init generates a
new project; projects_install brings an existing repository in. Both work
locally; nothing reaches a remote host until projects_push, which creates a
repository visible to others — confirm with the user before calling it.

Every project follows git-flow: work happens on <kind>/<code> branches
started with branches_start, never directly on main or develop. Finish with
pull_requests_propose (preview) and pull_requests_open (on approval), which
pushes new commits to a pull request already open; branches_push pushes
the branch on its own. branches_rules explains the rules when in doubt.

releases_create and deployments_create default to dry runs: show the user what would happen,
then call again with dry_run=false. deployments_rollback changes what is live; ask first."""

RULES = """
Rules, whatever the transport:
- Git-flow always: never commit on main, master or develop; every change
  starts on a <kind>/<code>[-slug] branch from branches_start, and a pull
  request is opened only after branches_audit passes and the user approved
  the preview from pull_requests_propose. Commit messages follow Conventional
  Commits; one commit per concern.
- The platform is reached only through these tools. Never call its HTTP
  API, its web app or the code host's API directly (no curl, fetch, gh api
  or hand-written requests), never read or forge its tokens and never run
  git push, gh pr create or a deploy command to bypass a tool: the tools
  carry the role, the scope and the audit trail; a direct call has none.
- Before an action that leaves the machine — push, pull request, release,
  deploy, rollback, removing an app or a project, deleting a repository —
  show what will happen and wait for an explicit yes. Dry runs first.
- When a tool refuses, report its reason and stop; do not look for another
  way around the permission.
"""

REMOTE_INSTRUCTIONS = """Operate apps on a hosted Action Platform.

These tools act on the platform the CLI is logged in to (`action-platform
login <server>`), not on files on this machine, and with the role the
account has in its organization (owner, admin or member) and, for a member,
in the team that owns each project (maintainer, deployer, developer or viewer;
a project outside the member's teams does not exist for them)
narrowed by the token's scope (read, write, release, admin, chosen at
login) and reach (one organization or all of them, optionally one project
or app — pass `organization` to organization-level tools when it spans
all): a
refused call names the missing permission or scope. Start with organizations_whoami (who,
where, what is allowed) or apps_context (which platform app the local
checkout is); organizations_list, projects_list, teams_list and
members_list describe the organization; projects_create, teams_create,
teams_members_add, teams_members_update, projects_assign, members_role,
members_invitations_create, members_invitations_delete, teams_members_remove and members_remove change it when the
role and the token's scope allow; organizations_leave takes the token's own
person out (ask first). members_invitations_create emails the link when the
platform has SMTP; otherwise hand the person its link. Every app is a repository the platform has cloned:
apps_sync before auditing, editing or releasing so the clone is current.

Work follows git-flow: branches_issue when the work has no issue yet (its
number is the code), branches_start, then apps_configure / apps_cloud /
services_add, then branches_commit (which can create the branch and open the
pull request in one call), or pull_requests_propose + pull_requests_open.
Commits made in the local checkout (a regenerated lockfile) reach the code
host with branches_push: the platform checks git-flow on them and pushes
with its credentials as a job, opening or updating the pull request too.
pull_requests_merge merges it once CI is green, the reviews are in, it is
not a draft and git-flow passes; it needs app.release and defaults to a
dry run. Protected branches refuse direct commits.

releases_create and deployments_create default to dry runs: show the user what would happen,
then call again with dry_run=false. Stable versions come only from
main/master; pass `branch` to release from another branch. Before a deploy,
releases_readiness says whether the release can reach the scope; a deployment
with background=true answers `queued` and deployments_wait follows it, and an
import, a scan and a readiness check wait for the platform and answer their
result. apps_remove deletes the platform's clone; ask first.

Adopting what exists: organizations_preview before
organizations_import, set_app_ci to connect the pipeline that already builds
an app, deployments_record for what it shipped.

Agent sessions: the CLI installs hooks for Claude Code that open and close a
session on their own, and the platform adds a branch, commit, push, pull
request, merge or issue made without `session_id` to the caller's newest open
session on that app. Without such a hook (Codex, Cursor, any other client),
call agent_sessions_create once when the work starts, pass its id as
`session_id` on the tools that take it, and call agent_sessions_close when the
work ends."""


PROFILES_INSTRUCTIONS = """

This server acts on more than one platform, one per profile: {names}. Every
tool that reaches a platform takes `profile`; without it the tool acts on
{default}. whoami lists each profile with its server and whether it is
logged in. A profile that is not logged in refuses with the command that
logs it in; never retry the call on another profile."""


class PlatformMCP(MCPServer):
    """The MCP server whose argument errors read as one line naming each field, instead of pydantic's report, and whose listing shows one name per operation: deprecated names stay callable but are left out of `tools/list`."""

    async def _handle_list_tools(self, ctx, params):
        answer = await super()._handle_list_tools(ctx, params)
        answer.tools = [
            t for t in answer.tools if not catalog.deprecated(t.description)
        ]

        return answer

    async def call_tool(self, name: str, arguments: dict[str, Any], context=None):
        try:
            return await super().call_tool(name, arguments, context)
        except ToolError as exc:
            cause = exc.__cause__

            if not isinstance(cause, ValidationError):
                raise

            raise ToolError(f"{name}: {argument_problems(cause)}") from cause


def argument_problems(error: ValidationError) -> str:
    """Each rejected argument in a few words: `missing required argument: id`."""
    problems = []

    for item in error.errors():
        field = ".".join(str(part) for part in item["loc"])

        if item["type"] == "missing":
            problems.append(f"missing required argument: {field}")
        else:
            problems.append(f"invalid argument {field}: {item['msg']}")

    return "; ".join(problems)


def build(
    remote: str | None = None,
    admin: bool = False,
    profiles: list[str] | None = None,
    toolsets: list[str] | None = None,
) -> MCPServer:
    """Assemble the server. Local: tools call the core modules directly — same code path as the CLI.
    Remote: tools call a hosted platform with the token from `action-platform login`; `profiles` names the profiles to act on, and with two or more every tool takes `profile`.
    `admin` also serves the platform internals kept for debugging: jobs and connections. `toolsets` keeps only the tools of those domains (see `capabilities`)."""
    if profiles and len(profiles) == 1:
        os.environ["AP_PROFILE"] = profiles[0]

    if remote is not None or profiles:
        instructions = REMOTE_INSTRUCTIONS
        served = Profiles(profiles) if profiles and len(profiles) > 1 else None

        if served is None:
            client = Remote.from_credentials(remote or None)
        else:
            client = ProfiledRemote(served)
            instructions += PROFILES_INSTRUCTIONS.format(
                names=", ".join(served.names), default=served.default
            )

        mcp = PlatformMCP(
            "action-platform", instructions=instructions + RULES, version=__version__
        )
        target = mcp if served is None else ProfiledServer(mcp, served)
        remote_tools.register(target, client, admin)
        flow.register_rules(mcp)
        prompts.register_remote(mcp)
        catalog.register(mcp, client, target)
        mcp.middleware.append(next_steps.middleware(mcp))
        mcp.middleware.append(_name_the_client(client))
        mcp.middleware.append(_check_the_version(client))

        if toolsets:
            catalog.apply_toolsets(mcp, toolsets)

        return mcp

    mcp = PlatformMCP(
        "action-platform", instructions=INSTRUCTIONS + RULES, version=__version__
    )

    matrix.register(mcp)
    feedback.register(mcp)
    project.register(mcp)
    flow.register(mcp)
    lifecycle.register(mcp)
    next_actions.register(mcp)
    ci.register(mcp)
    prompts.register(mcp)

    if admin:
        admin_tools.register(mcp)

    registry.installed().register(mcp, None, annotations.tool)
    catalog.register(mcp)
    mcp.middleware.append(next_steps.middleware(mcp))

    if toolsets:
        catalog.apply_toolsets(mcp, toolsets)

    return mcp


def _name_the_client(client: Remote):
    """Every message carries the session; its `clientInfo` is the program on the other side (Claude Code, Codex, Cursor…). Hand that name to the platform so the token page can show who uses it."""

    async def middleware(ctx, call_next):
        params = getattr(ctx.session, "client_params", None)
        info = getattr(params, "clientInfo", None)

        if info is not None and getattr(info, "name", None):
            version = getattr(info, "version", None)
            client.client = f"{info.name}/{version}" if version else str(info.name)

        return await call_next(ctx)

    return middleware


def _check_the_version(client: Remote):
    """On the first tool call, ask the platform which library version its briefs need; when this server is older, that call's answer ends with how to upgrade."""
    checked = False

    async def middleware(ctx, call_next):
        nonlocal checked
        result = await call_next(ctx)

        if checked or ctx.method != "tools/call":
            return result

        checked = True

        try:
            who = await asyncio.to_thread(client.whoami)
        except (ActionPlatformError, OSError):
            return result

        notice = outdated(who.min_client_version)
        content = result.get("content") if isinstance(result, dict) else None

        if notice is None or not isinstance(content, list):
            return result

        return {**result, "content": [*content, {"type": "text", "text": notice}]}

    return middleware


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="action-platform-mcp",
        description="Expose the Action Platform as MCP tools.",
    )
    parser.add_argument(
        "--http",
        action="store_true",
        help="Serve streamable HTTP on --host/--port instead of stdio.",
    )
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument(
        "--admin",
        action="store_true",
        help="Also serve the platform internals kept for debugging: jobs and connections.",
    )
    parser.add_argument(
        "--remote",
        nargs="?",
        const="",
        default=None,
        metavar="SERVER",
        help="Act on the hosted platform from `action-platform login` (optionally which one) instead of local files.",
    )
    parser.add_argument(
        "--profile",
        action="append",
        default=None,
        metavar="NAME",
        help="Act on the platform this profile is logged in to (implies --remote). Repeat to serve several; each tool then takes `profile`, the first is the default. Default: AP_MCP_PROFILES (comma-separated).",
    )
    parser.add_argument(
        "--toolsets",
        default=None,
        metavar="LIST",
        help="Serve only the tools of these comma-separated domains (plus orientation): "
        + ", ".join(catalog.DOMAINS)
        + ". Default: every tool.",
    )
    args = parser.parse_args(argv)

    try:
        args.toolsets = catalog.check_toolsets(
            [n.strip() for n in (args.toolsets or "").split(",") if n.strip()]
        )
    except ActionPlatformError as e:
        parser.error(str(e))

    try:
        args.profile = names(args.profile, os.environ.get("AP_MCP_PROFILES"))
    except ActionPlatformError as e:
        parser.error(str(e))

    if args.remote and len(args.profile) > 1:
        parser.error(
            "--remote SERVER takes one platform; with several profiles each profile names its own"
        )

    return args


def main(argv: list[str] | None = None) -> None:
    utf8()
    bootstrap("mcp")
    args = parse_args(argv)
    mcp = build(
        remote=args.remote,
        admin=args.admin,
        profiles=args.profile,
        toolsets=args.toolsets,
    )

    if args.http:
        mcp.run(transport="streamable-http", host=args.host, port=args.port)
        return

    mcp.run()


if __name__ == "__main__":
    main()
