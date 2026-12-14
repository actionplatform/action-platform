"""Typer app assembly."""

import os

import click
import typer
from typer.core import TyperGroup

from action_platform.cli import alias
from action_platform.cli.commands import (
    access as access_cmd,
    admin as admin_cmd,
    agents as agents_cmd,
    alerts as alerts_cmd,
    app as app_cmd,
    branch as branch_cmd,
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
    login as login_cmd,
    logs as logs_cmd,
    mcp as mcp_cmd,
    merge as merge_cmd,
    metrics as metrics_cmd,
    notes as notes_cmd,
    pipelines as pipelines_cmd,
    plugin as plugin_cmd,
    pr as pr_cmd,
    projects as projects_cmd,
    protection as protection_cmd,
    push as push_cmd,
    release as release_cmd,
    releases as releases_cmd,
    scopes as scopes_cmd,
    secrets as secrets_cmd,
    service as service_cmd,
    services as services_cmd,
    traces as traces_cmd,
)
from action_platform.core import home
from action_platform.plugins import registry

ORDER = [
    "login",
    "logout",
    "whoami",
    "init",
    "install",
    "cloud",
    "service",
    "secrets",
    "app",
    "projects",
    "context",
    "agent-sessions",
    "events",
    "issue",
    "branch",
    "push",
    "pr",
    "merge",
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
    "hub",
    "plugin",
    "mcp",
]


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


SESSION = "Session"
PROJECT = "Project"
GITFLOW = "Git-flow"
RELEASE = "Release & deploy"
OBSERVE = "Observe"
HOST = "Code host & CI"
ORGANIZATION = "Organization"
EXTEND = "Extend"

app.command("login", rich_help_panel=SESSION)(login_cmd.login)
app.command("logout", rich_help_panel=SESSION)(login_cmd.logout)
app.command("whoami", rich_help_panel=SESSION)(login_cmd.whoami)

app.command("init", rich_help_panel=PROJECT)(init_cmd.run)
app.command("install", rich_help_panel=PROJECT)(install_cmd.run)
app.add_typer(cloud_cmd.app, name="cloud", rich_help_panel=PROJECT)
app.add_typer(service_cmd.app, name="service", rich_help_panel=PROJECT)
app.add_typer(services_cmd.app, name="services", rich_help_panel=PROJECT)
app.add_typer(secrets_cmd.app, name="secrets", rich_help_panel=PROJECT)
app.add_typer(app_cmd.app, name="app", rich_help_panel=PROJECT)
app.add_typer(projects_cmd.app, name="projects", rich_help_panel=PROJECT)
app.add_typer(notes_cmd.app, name="context", rich_help_panel=PROJECT)
app.add_typer(agents_cmd.app, name="agent-sessions", rich_help_panel=PROJECT)
app.add_typer(events_cmd.app, name="events", rich_help_panel=PROJECT)

app.command("issue", rich_help_panel=GITFLOW)(issue_cmd.run)
app.command("branch", rich_help_panel=GITFLOW)(branch_cmd.run)
app.command("push", rich_help_panel=GITFLOW)(push_cmd.run)
app.command("pr", rich_help_panel=GITFLOW)(pr_cmd.run)
app.command("merge", rich_help_panel=GITFLOW)(merge_cmd.run)
app.add_typer(gitflow_cmd.app, name="gitflow", rich_help_panel=GITFLOW)
app.command("gitflow-check", hidden=True)(gitflow_cmd.check)
app.command("hook", hidden=True)(gitflow_cmd.hook)

app.add_typer(releases_cmd.app, name="releases", rich_help_panel=RELEASE)
app.command("release", hidden=True)(
    alias.command("release", "releases create", release_cmd.run)
)
app.command("readiness", hidden=True)(
    alias.command("readiness", "releases readiness", deploy_cmd.readiness)
)
app.command("deploy", hidden=True)(
    alias.command("deploy", "deployments create", deploy_cmd.run)
)
app.command("rollback", hidden=True)(
    alias.command("rollback", "deployments rollback", deploy_cmd.rollback)
)
app.command("destroy", hidden=True)(
    alias.command("destroy", "deployments destroy", deploy_cmd.destroy)
)

app.add_typer(deployments_cmd.app, name="deployments", rich_help_panel=OBSERVE)
app.command("diagnose", rich_help_panel=OBSERVE)(deploy_cmd.diagnose)
app.add_typer(scopes_cmd.app, name="scopes", rich_help_panel=OBSERVE)
app.add_typer(metrics_cmd.app, name="metrics", rich_help_panel=OBSERVE)
app.add_typer(logs_cmd.app, name="logs", rich_help_panel=OBSERVE)
app.add_typer(traces_cmd.app, name="traces", rich_help_panel=OBSERVE)
app.add_typer(alerts_cmd.app, name="alerts", rich_help_panel=OBSERVE)
app.command("insights", hidden=True)(
    alias.command("insights", "metrics delivery", insights_cmd.insights)
)

app.add_typer(pipelines_cmd.app, name="pipelines", rich_help_panel=HOST)
app.add_typer(host_cmd.app, name="host", rich_help_panel=HOST)

app.add_typer(access_cmd.app, name="access", rich_help_panel=ORGANIZATION)

app.add_typer(hub_cmd.app, name="hub", rich_help_panel=EXTEND)
app.add_typer(plugin_cmd.app, name="plugin", rich_help_panel=EXTEND)
app.command("mcp", rich_help_panel=EXTEND)(mcp_cmd.run)
app.command("feedback", rich_help_panel=EXTEND)(feedback_cmd.run)
app.command("deploy-record", hidden=True)(
    alias.command("deploy-record", "deployments record", deploy_cmd.record)
)
app.add_typer(admin_cmd.app, name="admin", hidden=True)
app.add_typer(alias.group("jobs", "admin jobs", jobs_cmd.app), name="jobs", hidden=True)
app.add_typer(
    alias.group("connection", "admin connection", connection_cmd.app),
    name="connection",
    hidden=True,
)
app.add_typer(alias.group("ci", "pipelines", ci_cmd.app), name="ci", hidden=True)
app.add_typer(
    alias.group("github", "host settings", github_cmd.app), name="github", hidden=True
)
app.add_typer(
    alias.group("protection", "host protection", protection_cmd.app),
    name="protection",
    hidden=True,
)
registry.installed().register(None, app)
