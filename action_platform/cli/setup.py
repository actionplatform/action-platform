"""Typer app assembly."""

import os

import click
import typer
from typer.core import TyperGroup

from action_platform.cli import alias, session_hooks
from action_platform.cli.commands import (
    access as access_cmd,
    admin as admin_cmd,
    agent_hook as agent_hook_cmd,
    agent_tokens as agent_tokens_cmd,
    agents as agents_cmd,
    alerts as alerts_cmd,
    app as app_cmd,
    branch as branch_cmd,
    branches as branches_cmd,
    ci as ci_cmd,
    cloud as cloud_cmd,
    connection as connection_cmd,
    deploy as deploy_cmd,
    deployments as deployments_cmd,
    events as events_cmd,
    feedback as feedback_cmd,
    gitflow as gitflow_cmd,
    github as github_cmd,
    host as host_cmd,
    hub as hub_cmd,
    init as init_cmd,
    insights as insights_cmd,
    install as install_cmd,
    issue as issue_cmd,
    jobs as jobs_cmd,
    live as live_cmd,
    login as login_cmd,
    logs as logs_cmd,
    mcp as mcp_cmd,
    merge as merge_cmd,
    metrics as metrics_cmd,
    notes as notes_cmd,
    pipelines as pipelines_cmd,
    plugin as plugin_cmd,
    plugins as plugins_cmd,
    pr as pr_cmd,
    projects as projects_cmd,
    protection as protection_cmd,
    pull_requests as pull_requests_cmd,
    push as push_cmd,
    release as release_cmd,
    releases as releases_cmd,
    scopes as scopes_cmd,
    secrets as secrets_cmd,
    service as service_cmd,
    services as services_cmd,
    teams as teams_cmd,
    traces as traces_cmd,
)
from action_platform.core import home
from action_platform.core.operations import LEGACY_CLI_GROUPS, OPERATIONS
from action_platform.plugins import registry

ORDER = [
    "login",
    "logout",
    "whoami",
    "init",
    "install",
    "cloud",
    "services",
    "secrets",
    "apps",
    "projects",
    "context",
    "agent-sessions",
    "events",
    "live",
    "branches",
    "pull-requests",
    "gitflow",
    "releases",
    "deployments",
    "diagnose",
    "scopes",
    "metrics",
    "logs",
    "traces",
    "alerts",
    "pipelines",
    "host",
    "access",
    "teams",
    "hub",
    "plugin",
    "plugins",
    "mcp",
]


COMMAND_ALIASES = {
    "releases_create": release_cmd.run,
    "releases_readiness": deploy_cmd.readiness,
    "deployments_create": deploy_cmd.run,
    "deployments_rollback": deploy_cmd.rollback,
    "deployments_destroy": deploy_cmd.destroy,
    "deployments_record": deploy_cmd.record,
    "metrics_delivery": insights_cmd.insights,
    "branches_issue": issue_cmd.run,
    "branches_start": branch_cmd.run,
    "branches_push": push_cmd.run,
    "branches_prune": branches_cmd.prune,
    "pull_requests_open": pr_cmd.run,
    "pull_requests_merge": merge_cmd.run,
}

GROUP_ALIASES = {
    "service": service_cmd.app,
    "app": app_cmd.legacy,
    "jobs": jobs_cmd.app,
    "connection": connection_cmd.app,
    "ci": ci_cmd.app,
    "github": github_cmd.app,
    "protection": protection_cmd.app,
}


class FlowGroup(TyperGroup):
    def list_commands(self, ctx: click.Context) -> list[str]:
        names = list(self.commands)

        return sorted(names, key=lambda n: ORDER.index(n) if n in ORDER else len(ORDER))


app = typer.Typer(
    cls=FlowGroup,
    name="action-platform",
    help="Standardize init, release, and deploy across any stack.",
    no_args_is_help=True,
    pretty_exceptions_enable=False,
)


@app.callback()
def main(
    ctx: typer.Context,
    profile: str = typer.Option(
        "",
        "--profile",
        envvar="AP_PROFILE",
        help="Keep credentials and plugin settings in ~/.action-platform/<profile>",
    ),
) -> None:
    if profile:
        os.environ["AP_PROFILE"] = profile
        home.profile()

    if ctx.invoked_subcommand not in {"agent-sessions", "mcp", "logout"}:
        session_hooks.auto()


SESSION = "Session"
PROJECT = "Project"
GITFLOW = "Git-flow"
RELEASE = "Release & deploy"
OBSERVE = "Observe"
HOST = "Code host & CI"
ORGANIZATION = "Organization"
LIVE = "Live"
EXTEND = "Extend"

app.command("login", rich_help_panel=SESSION)(login_cmd.login)
app.command("logout", rich_help_panel=SESSION)(login_cmd.logout)
app.command("whoami", rich_help_panel=SESSION)(login_cmd.whoami)

app.command("init", rich_help_panel=PROJECT)(init_cmd.run)
app.command("install", rich_help_panel=PROJECT)(install_cmd.run)
app.add_typer(cloud_cmd.app, name="cloud", rich_help_panel=PROJECT)
app.add_typer(services_cmd.app, name="services", rich_help_panel=PROJECT)
app.add_typer(secrets_cmd.app, name="secrets", rich_help_panel=PROJECT)
app.add_typer(app_cmd.app, name="apps", rich_help_panel=PROJECT)
app.add_typer(projects_cmd.app, name="projects", rich_help_panel=PROJECT)
app.add_typer(notes_cmd.app, name="context", rich_help_panel=PROJECT)
agents_cmd.app.add_typer(agent_hook_cmd.app, name="hook")
agents_cmd.app.add_typer(agent_tokens_cmd.app, name="tokens")
app.add_typer(agents_cmd.app, name="agent-sessions", rich_help_panel=PROJECT)
app.add_typer(events_cmd.app, name="events", rich_help_panel=PROJECT)

app.add_typer(branches_cmd.app, name="branches", rich_help_panel=GITFLOW)
app.add_typer(pull_requests_cmd.app, name="pull-requests", rich_help_panel=GITFLOW)
app.add_typer(gitflow_cmd.app, name="gitflow", rich_help_panel=GITFLOW)
app.command("gitflow-check", hidden=True)(gitflow_cmd.check)
app.command("hook", hidden=True)(gitflow_cmd.hook)

app.add_typer(releases_cmd.app, name="releases", rich_help_panel=RELEASE)
app.add_typer(deployments_cmd.app, name="deployments", rich_help_panel=OBSERVE)
app.command("diagnose", rich_help_panel=OBSERVE)(deploy_cmd.diagnose)
app.add_typer(scopes_cmd.app, name="scopes", rich_help_panel=OBSERVE)
app.add_typer(metrics_cmd.app, name="metrics", rich_help_panel=OBSERVE)
app.add_typer(logs_cmd.app, name="logs", rich_help_panel=OBSERVE)
app.add_typer(traces_cmd.app, name="traces", rich_help_panel=OBSERVE)
app.add_typer(alerts_cmd.app, name="alerts", rich_help_panel=OBSERVE)

app.add_typer(pipelines_cmd.app, name="pipelines", rich_help_panel=HOST)
app.add_typer(host_cmd.app, name="host", rich_help_panel=HOST)

app.add_typer(access_cmd.app, name="access", rich_help_panel=ORGANIZATION)
app.add_typer(teams_cmd.app, name="teams", rich_help_panel=ORGANIZATION)
app.add_typer(plugins_cmd.app, name="plugins", rich_help_panel=ORGANIZATION)

app.add_typer(live_cmd.app, name="live", rich_help_panel=LIVE)

app.add_typer(hub_cmd.app, name="hub", rich_help_panel=EXTEND)
app.add_typer(plugin_cmd.app, name="plugin", rich_help_panel=EXTEND)
app.command("mcp", rich_help_panel=EXTEND)(mcp_cmd.run)
app.command("feedback", rich_help_panel=EXTEND)(feedback_cmd.run)
app.add_typer(admin_cmd.app, name="admin", hidden=True)

for tool, target in COMMAND_ALIASES.items():
    for old in OPERATIONS[tool].legacy_cli:
        if " " not in old:
            app.command(old, hidden=True)(
                alias.command(old, OPERATIONS[tool].command, target)
            )

for old, target_group in GROUP_ALIASES.items():
    app.add_typer(
        alias.group(old, LEGACY_CLI_GROUPS[old], target_group), name=old, hidden=True
    )

registry.installed().register(None, app)
