"""`action-platform branches <verb>` — start, push and audit the branches of the app, and open its issues."""

from __future__ import annotations

import typer

from action_platform.cli.commands import (
    branch as branch_cmd,
    gitflow as gitflow_cmd,
    issue as issue_cmd,
    push as push_cmd,
)

app = typer.Typer(
    help="Branches of the app: start one from an issue, push it, audit it against git-flow, print the rules.",
    no_args_is_help=True,
)

app.command("start")(branch_cmd.run)
app.command("push")(push_cmd.run)
app.command("issue")(issue_cmd.run)
app.command("audit")(gitflow_cmd.audit)
app.command("rules")(gitflow_cmd.rules_)
