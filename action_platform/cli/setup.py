"""Typer app assembly."""

import os

import click
import typer
from typer.core import TyperGroup

from action_platform.cli.commands import (
    access as access_cmd,
    app as app_cmd,
    branch as branch_cmd,
    ci as ci_cmd,
    cloud as cloud_cmd,
    connection as connection_cmd,
    deploy as deploy_cmd,
    gitflow as gitflow_cmd,
    github as github_cmd,
    init as init_cmd,
    insights as insights_cmd,
    install as install_cmd,
    issue as issue_cmd,
    login as login_cmd,
    mcp as mcp_cmd,
    merge as merge_cmd,
    plugin as plugin_cmd,
    pr as pr_cmd,
    protection as protection_cmd,
    push as push_cmd,
    release as release_cmd,
    service as service_cmd,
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
    "app",
    "issue",
    "branch",
    "push",
    "pr",
    "merge",
    "gitflow",
    "release",
    "readiness",
    "deploy",
    "rollback",
    "destroy",
    "deployments",
    "deploy-record",
    "diagnose",
    "logs",
    "scopes",
    "insights",
    "ci",
    "github",
    "protection",
    "access",
    "connection",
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
app.add_typer(app_cmd.app, name="app", rich_help_panel=PROJECT)

app.command("issue", rich_help_panel=GITFLOW)(issue_cmd.run)
app.command("branch", rich_help_panel=GITFLOW)(branch_cmd.run)
app.command("push", rich_help_panel=GITFLOW)(push_cmd.run)
app.command("pr", rich_help_panel=GITFLOW)(pr_cmd.run)
app.command("merge", rich_help_panel=GITFLOW)(merge_cmd.run)
app.command("gitflow", rich_help_panel=GITFLOW)(gitflow_cmd.run)
app.command("gitflow-check", hidden=True)(gitflow_cmd.check)

app.command("release", rich_help_panel=RELEASE)(release_cmd.run)
app.command("readiness", rich_help_panel=RELEASE)(deploy_cmd.readiness)
app.command("deploy", rich_help_panel=RELEASE)(deploy_cmd.run)
app.command("rollback", rich_help_panel=RELEASE)(deploy_cmd.rollback)
app.command("destroy", rich_help_panel=RELEASE)(deploy_cmd.destroy)

app.command("deployments", rich_help_panel=OBSERVE)(deploy_cmd.deployments)
app.command("deploy-record", rich_help_panel=OBSERVE)(deploy_cmd.record)
app.command("diagnose", rich_help_panel=OBSERVE)(deploy_cmd.diagnose)
app.command("logs", rich_help_panel=OBSERVE)(deploy_cmd.logs)
app.command("scopes", rich_help_panel=OBSERVE)(deploy_cmd.scopes)
app.command("insights", rich_help_panel=OBSERVE)(insights_cmd.insights)

app.add_typer(ci_cmd.app, name="ci", rich_help_panel=HOST)
app.add_typer(github_cmd.app, name="github", rich_help_panel=HOST)
app.add_typer(protection_cmd.app, name="protection", rich_help_panel=HOST)

app.add_typer(access_cmd.app, name="access", rich_help_panel=ORGANIZATION)
app.add_typer(connection_cmd.app, name="connection", rich_help_panel=ORGANIZATION)

app.add_typer(plugin_cmd.app, name="plugin", rich_help_panel=EXTEND)
app.command("mcp", rich_help_panel=EXTEND)(mcp_cmd.run)
registry.installed().register(None, app)
