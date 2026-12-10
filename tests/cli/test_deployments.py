"""`action-platform deployments <verb>`: the verbs, the dry run unless --yes, and the old names that still work."""

from __future__ import annotations

import json
import re
from types import SimpleNamespace

import pytest
from rich.console import Console
from typer.testing import CliRunner

from action_platform.cli.commands import deploy as deploy_cmd
from action_platform.cli.setup import app
from action_platform.core.context import DeployResult
from action_platform.remote import client
from action_platform.remote.schemas import Deployments, JobLogs, JobQueued, ProjectRow

PROJECT = ProjectRow(
    id="p1",
    name="Shop",
    slug="shop",
    apps=[{"id": "d1", "name": "orders", "registry_id": "r1"}],
)
GONE = "the old name goes away in the next minor release"


def row(id: str, status: str, when: str, job: str | None = "job-secret") -> dict:
    return {
        "id": id,
        "target": "web",
        "kind": "docker",
        "stage": "prod",
        "version": "1.4.0",
        "status": status,
        "executor": "platform",
        "job_id": job,
        "started_at": when,
        "error": "boom" if status == "failure" else None,
    }


class Platform:
    def __init__(self) -> None:
        self.rows = [
            row("old", "success", "2026-12-01T10:00:00"),
            row("new", "running", "2026-12-02T10:00:00"),
        ]
        self.reads: list[tuple[str, int]] = []
        self.finished = False

    def projects(self, organization=None):
        return [PROJECT]

    def deployments(self, project, app, **filters):
        return Deployments(targets=[], deployments=self.rows)

    def job_logs(self, id, after=0):
        self.reads.append((id, after))

        return JobLogs(
            lines=[{"seq": after, "line": "building"}],
            next=after + 1,
            status="done" if self.finished or after else "running",
            finished=bool(after) or self.finished,
        )


class Link:
    server = "https://p.example"

    def __init__(self) -> None:
        self.sent: list[tuple] = []

    def deploy(self, stage, dry_run, version, target, reason, gates):
        self.sent.append(("deploy", dry_run))

        return [DeployResult(target="web", ok=True, version="1.4.0")]

    def rollback(self, version, target, stage, dry_run=False, reason=None):
        self.sent.append(("rollback", dry_run))

        return [DeployResult(target="web", ok=True, version="1.3.0")]

    def destroy(self, target, stage):
        self.sent.append(("destroy",))

        return JobQueued(job="job-secret", poll="x", status="queued")

    def names_scope(self, stage):
        return None


@pytest.fixture
def platform(monkeypatch):
    found = Platform()
    monkeypatch.setattr(
        client.Remote, "from_credentials", classmethod(lambda cls: found)
    )

    return found


@pytest.fixture
def link(monkeypatch):
    found = Link()
    monkeypatch.setattr(deploy_cmd, "resolve", lambda cwd, app: found)

    return found


def squeezed(text: str) -> str:
    bare = re.sub(r"\x1b\[[0-9;]*m", "", text)

    return " ".join(re.sub(r"[│╭╮╰╯─]", " ", bare).split())


def run(*args: str):
    return CliRunner(mix_stderr=False).invoke(app, list(args))


def test_create_is_a_dry_run_unless_yes(link):
    dry = run("deployments", "create", "--scope", "prod")
    real = run("deployments", "create", "--scope", "prod", "--yes")

    assert (dry.exit_code, real.exit_code) == (0, 0)
    assert link.sent == [("deploy", True), ("deploy", False)]
    assert "run again with --yes to deploy" in dry.stdout
    assert "run again with --yes" not in real.stdout


def test_create_takes_dry_run_as_the_default_said_out_loud(link):
    result = run("deployments", "create", "--scope", "prod", "--dry-run")

    assert result.exit_code == 0
    assert link.sent == [("deploy", True)]
    assert "run again with --yes to deploy" in result.stdout


def test_dry_run_with_yes_is_refused_and_nothing_is_sent(link):
    result = run("deployments", "create", "--scope", "prod", "--dry-run", "--yes")

    assert result.exit_code == 2
    assert "--dry-run and --yes are opposites" in squeezed(result.stderr)
    assert link.sent == []


def test_rollback_takes_dry_run_and_refuses_it_with_yes(link):
    dry = run("deployments", "rollback", "--scope", "prod", "--dry-run")
    both = run("deployments", "rollback", "--scope", "prod", "--dry-run", "--yes")

    assert dry.exit_code == 0
    assert both.exit_code == 2
    assert link.sent == [("rollback", True)]


def test_the_deploy_alias_keeps_deploying_for_real_and_says_the_new_name(link):
    result = run("deploy", "--scope", "prod")

    assert result.exit_code == 0
    assert link.sent == [("deploy", False)]
    assert "`deploy` is now `deployments create`" in result.stderr
    assert GONE in result.stderr


def test_the_deploy_alias_still_takes_dry_run(link):
    run("deploy", "--dry-run", "--scope", "prod")

    assert link.sent == [("deploy", True)]


def test_rollback_on_the_platform_is_a_dry_run_unless_yes(link):
    dry = run("deployments", "rollback", "1.3.0", "--scope", "prod")
    real = run("deployments", "rollback", "1.3.0", "--scope", "prod", "--yes")

    assert (dry.exit_code, real.exit_code) == (0, 0)
    assert link.sent == [("rollback", True), ("rollback", False)]
    assert "run again with --yes to roll back" in dry.stdout


def test_the_rollback_alias_rolls_back_for_real_and_says_the_new_name(link):
    result = run("rollback", "1.3.0", "--scope", "prod")

    assert result.exit_code == 0
    assert link.sent == [("rollback", False)]
    assert "`rollback` is now `deployments rollback`" in result.stderr


def test_rollback_without_a_platform_needs_yes_and_then_runs_here(monkeypatch):
    ran: list[dict] = []
    monkeypatch.setattr(deploy_cmd, "resolve", lambda cwd, app: None)
    monkeypatch.setattr(
        deploy_cmd,
        "_tool",
        lambda: SimpleNamespace(rollback=lambda **kw: ran.append(kw)),
    )

    refused = run("deployments", "rollback", "1.3.0")

    assert refused.exit_code != 0
    assert ran == []

    result = run("deployments", "rollback", "1.3.0", "--yes")

    assert result.exit_code == 0
    assert ran == [{"target": None, "to_version": "1.3.0", "stage": None}]


def test_the_old_rollback_without_a_platform_runs_here_as_before(monkeypatch):
    ran: list[dict] = []
    monkeypatch.setattr(deploy_cmd, "resolve", lambda cwd, app: None)
    monkeypatch.setattr(
        deploy_cmd,
        "_tool",
        lambda: SimpleNamespace(rollback=lambda **kw: ran.append(kw)),
    )

    result = run("rollback", "1.3.0")

    assert result.exit_code == 0
    assert ran == [{"target": None, "to_version": "1.3.0", "stage": None}]


def test_destroy_lives_under_deployments_and_keeps_its_old_name(link):
    new = run("deployments", "destroy", "--scope", "prod", "--yes")
    old = run("destroy", "--scope", "prod", "--yes")

    assert (new.exit_code, old.exit_code) == (0, 0)
    assert link.sent == [("destroy",), ("destroy",)]
    assert new.stderr == ""
    assert "`destroy` is now `deployments destroy`" in old.stderr
    assert "job-secret" not in new.stdout + old.stdout


def test_destroy_still_asks_without_yes(link):
    result = run("deployments", "destroy", "--scope", "prod")

    assert result.exit_code != 0
    assert link.sent == []


def test_a_queued_deploy_points_to_the_deployment_logs_and_never_a_job(monkeypatch):
    console = Console(record=True, width=200)
    monkeypatch.setattr(deploy_cmd, "console", console)

    deploy_cmd.queued(
        JobQueued(job="job-secret", poll="x", status="queued"),
        "deploy",
        "https://p.example",
        "orders",
    )
    deploy_cmd.queued(
        JobQueued(job="job-secret", poll="x", status="queued"), "deploy", "s"
    )
    text = console.export_text()

    assert "action-platform deployments logs --follow --app orders" in text
    assert "action-platform deployments logs --follow\n" in text
    assert "job-secret" not in text
    assert "jobs logs" not in text


def test_get_prints_the_latest_without_a_job_id(platform):
    result = run("deployments", "get", "--app", "r1")

    assert result.exit_code == 0
    assert json.loads(result.stdout)["id"] == "new"
    assert "job" not in result.stdout


def test_get_takes_an_id(platform):
    result = run("deployments", "get", "old", "--app", "r1")

    assert json.loads(result.stdout)["id"] == "old"


def test_get_an_unknown_id_fails_with_the_reason(platform):
    result = run("deployments", "get", "zz", "--app", "r1")

    assert result.exit_code != 0
    assert "no deployment 'zz'" in str(result.exception)


def test_status_prints_the_lifecycle_status(platform):
    latest = run("deployments", "status", "--app", "r1")
    old = run("deployments", "status", "old", "--app", "r1")

    assert latest.stdout.startswith("running  web 1.4.0 prod")
    assert old.stdout.startswith("succeeded  web 1.4.0 prod")


def test_logs_read_the_job_of_the_latest_deployment_without_naming_it(platform):
    result = run("deployments", "logs", "--app", "r1")

    assert result.exit_code == 0
    assert "building" in result.stdout
    assert platform.reads == [("job-secret", 0)]
    assert "job-secret" not in result.stdout + result.stderr
    assert "deployment" not in result.stdout.replace("building", "")


def test_logs_follow_keeps_reading_until_the_job_finishes(platform, monkeypatch):
    monkeypatch.setattr("time.sleep", lambda s: None)

    result = run("deployments", "logs", "new", "--follow", "--app", "r1")

    assert result.exit_code == 0
    assert platform.reads == [("job-secret", 0), ("job-secret", 1)]
    assert result.stdout.count("building") == 2
    assert "deployment succeeded" in result.stdout


def test_logs_of_a_deployment_made_elsewhere_say_so(platform):
    platform.rows = [row("ci", "success", "2026-12-01T10:00:00", job=None)]

    result = run("deployments", "logs", "--app", "r1")

    assert result.exit_code != 0
    assert "no log here" in str(result.exception)


@pytest.mark.parametrize(
    "status,code", [("success", 0), ("failure", 1), ("cancelled", 1)]
)
def test_wait_exits_by_how_the_deployment_ended(platform, status, code):
    platform.rows = [row("new", status, "2026-12-02T10:00:00")]

    result = run("deployments", "wait", "--app", "r1")

    assert result.exit_code == code
    assert "job-secret" not in result.stdout


def test_wait_follows_the_deployment_until_it_finishes(platform, monkeypatch):
    states = iter([["running"], ["failure"]])

    def read(project, app):
        status = next(states)[0]
        platform.rows = [row("new", status, "2026-12-02T10:00:00")]

        return Deployments(targets=[], deployments=platform.rows)

    platform.deployments = read
    monkeypatch.setattr("time.sleep", lambda s: None)

    result = run("deployments", "wait", "new", "--app", "r1")

    assert result.exit_code == 1
    assert "failed  web 1.4.0" in result.stdout
    assert "boom" in result.stdout


def test_wait_exits_non_zero_when_it_is_still_running_after_the_timeout(platform):
    result = run("deployments", "wait", "--timeout", "0", "--app", "r1")

    assert result.exit_code == 1
    assert "running  web 1.4.0" in result.stdout


def test_a_queued_release_does_not_point_to_deployment_logs(monkeypatch):
    console = Console(record=True, width=200)
    monkeypatch.setattr(deploy_cmd, "console", console)

    deploy_cmd.queued(
        JobQueued(job="job-secret", poll="x", status="queued"), "release", "s"
    )
    text = console.export_text()

    assert "deployments logs" not in text
    assert "job-secret" not in text


def test_list_marks_a_stale_deployment(platform, monkeypatch):
    stuck = {**row("stuck", "running", "2026-12-02T10:00:00"), "stale": True}
    monkeypatch.setattr(
        platform,
        "deployments",
        lambda project, app, **filters: Deployments(
            targets=[{"name": "web", "kind": "docker", "run_by": "jenkins"}],
            deployments=[stuck, row("old", "success", "2026-12-01T10:00:00")],
        ),
    )

    result = run("deployments", "list", "--app", "r1")

    assert result.exit_code == 0, result.output
    assert "running (stale)" in result.stdout
    assert "success (stale)" not in result.stdout


def test_list_shows_the_summary_and_asks_for_the_latest_few(platform, monkeypatch):
    asked = {}

    def deployments(project, app, **filters):
        asked.update(filters)

        return Deployments(
            targets=[{"name": "web", "kind": "docker", "run_by": "jenkins"}],
            summary=[
                {
                    "target": "web",
                    "stage": "prod",
                    "id": "new",
                    "version": "1.5.0",
                    "status": "running",
                    "executor": "jenkins",
                    "live_version": "1.4.0",
                }
            ],
            deployments=[row("new", "running", "2026-12-02T10:00:00")],
        )

    monkeypatch.setattr(platform, "deployments", deployments)

    result = run("deployments", "list", "--app", "r1", "--stage", "prod")

    assert result.exit_code == 0, result.output
    assert asked == {"limit": 10, "stage": "prod", "target": None}
    assert "prod: 1.5.0  running  live 1.4.0" in result.stdout
    assert "latest deployments" in result.stdout
