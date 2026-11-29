"""Typer app assembly."""

import os

import typer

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

app = typer.Typer(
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


app.command("init")(init_cmd.run)
app.command("install")(install_cmd.run)
app.command("branch")(branch_cmd.run)
app.command("gitflow")(gitflow_cmd.run)
app.command("gitflow-check", hidden=True)(gitflow_cmd.check)
app.command("pr")(pr_cmd.run)
app.command("push")(push_cmd.run)
app.command("merge")(merge_cmd.run)
app.command("issue")(issue_cmd.run)
app.command("release")(release_cmd.run)
app.command("deploy")(deploy_cmd.run)
app.command("rollback")(deploy_cmd.rollback)
app.command("diagnose")(deploy_cmd.diagnose)
app.command("readiness")(deploy_cmd.readiness)
app.command("scopes")(deploy_cmd.scopes)
app.command("logs")(deploy_cmd.logs)
app.command("destroy")(deploy_cmd.destroy)
app.command("deployments")(deploy_cmd.deployments)
app.command("deploy-record")(deploy_cmd.record)
app.command("mcp")(mcp_cmd.run)
app.command("login")(login_cmd.login)
app.command("logout")(login_cmd.logout)
app.command("whoami")(login_cmd.whoami)
app.command("insights")(insights_cmd.insights)
app.add_typer(app_cmd.app, name="app")
app.add_typer(cloud_cmd.app, name="cloud")
app.add_typer(service_cmd.app, name="service")
app.add_typer(plugin_cmd.app, name="plugin")
app.add_typer(access_cmd.app, name="access")
app.add_typer(ci_cmd.app, name="ci")
app.add_typer(github_cmd.app, name="github")
app.add_typer(protection_cmd.app, name="protection")
app.add_typer(connection_cmd.app, name="connection")
registry.installed().register(None, app)
