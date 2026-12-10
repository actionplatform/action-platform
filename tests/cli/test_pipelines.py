"""`action-platform pipelines <verb>`: the verbs on the platform and on a local CI server, no provider to pick, and the old `ci` group that still works."""

from __future__ import annotations

import json
import os
import re
from unittest import mock

import pytest
from typer.main import get_command
from typer.testing import CliRunner

from action_platform.cli.commands import pipelines as pipelines_cmd
from action_platform.cli.setup import app
from action_platform.core.exception import ConfigError
from action_platform.core.operations import SPEC
from action_platform.plugins import ci
from action_platform.remote import client
from action_platform.remote.schemas import (
    CiChecks,
    CiHostActivity,
    CiLogChunk,
    CiPipelineRun,
    CiPipelines,
    CiRunAction,
    CiRunDetail,
    CiStarted,
    ProjectRow,
)
from tests.plugins.test_ci import ENV, Server, plugged

KEPT = {
    k: v
    for k, v in os.environ.items()
    if k in ("HOME", "USERPROFILE", "HOMEDRIVE", "HOMEPATH")
}

PROJECT = ProjectRow(
    id="p1",
    name="Shop",
    slug="shop",
    organization={"id": "o1", "name": "Acme"},
    apps=[{"id": "d1", "name": "orders", "registry_id": "r1"}],
)
GONE = "the old name goes away in the next minor release"


class Platform:
    def __init__(self) -> None:
        self.calls: list[tuple] = []
        self.windows = [CiLogChunk(text="boom\n", next_start=5, more=False)]

    def projects(self, organization=None):
        return [PROJECT]

    def ci_pipelines(self, project, app, job, status, limit, organization=None):
        self.calls.append(("pipelines", project, app, job, status, limit, organization))

        return CiPipelines(
            kind="github_actions",
            jobs=[
                {"name": "ci.yml", "kind": "workflow", "label": "CI"},
                {"name": "deploy.yml", "kind": "workflow", "label": "Deploy"},
            ],
            runs=[CiPipelineRun(job="ci.yml", number=9, status="failure")],
            errors=[{"job": "old.yml", "error": "gone"}],
        )

    def ci_run(self, project, app, number, job, organization=None):
        self.calls.append(("run", number, job))

        return CiRunDetail(
            run=CiPipelineRun(job=job, number=number, status="queued"),
            job={"name": job, "kind": "ci", "label": "CI"},
            waiting="Waiting for next available executor",
        )

    def ci_checks(self, project, app, ref=None, organization=None):
        self.calls.append(("checks", ref))

        return CiChecks(
            kind="github_actions",
            ref=ref or "main",
            checks=[{"name": "test", "status": "failure", "run": 9, "job": "12"}],
        )

    def ci_queue(self, project, app, organization=None):
        self.calls.append(("queue",))

        return CiHostActivity(
            id="c1", name="Jenkins", kind="jenkins", queue=[], executors=[]
        )

    def ci_log(
        self,
        project,
        app,
        number,
        job,
        start,
        node,
        organization=None,
        tail=False,
        limit=None,
    ):
        self.calls.append(("log", number, job, start, node))

        if tail:
            self.calls.append(("tail", limit))

        return (
            self.windows.pop(0)
            if self.windows
            else CiLogChunk(text="", next_start=start, more=False)
        )

    def run_ci(self, project, app, ref, organization=None):
        self.calls.append(("start", ref))

        return CiStarted(id="7", ref=ref, url="https://ci/7")

    def cancel_ci_run(self, project, app, number, job="", organization=None):
        self.calls.append(("cancel", number, job))

        return CiRunAction(number=number, job=job, action="cancel")

    def retry_ci_run(self, project, app, number, job="", organization=None):
        self.calls.append(("retry", number, job))

        return CiRunAction(
            number=number, job=job, action="retry", url="https://ci/runs/9"
        )


@pytest.fixture
def platform(monkeypatch):
    found = Platform()
    monkeypatch.setattr(
        client.Remote, "from_credentials", classmethod(lambda cls: found)
    )
    monkeypatch.setattr(pipelines_cmd, "load", lambda: object())

    return found


@pytest.fixture
def local(monkeypatch):
    monkeypatch.setattr(pipelines_cmd, "load", lambda: None)
    monkeypatch.setattr(
        client.Remote,
        "from_credentials",
        classmethod(lambda cls: pytest.fail("the platform was reached")),
    )

    with plugged(), mock.patch.dict("os.environ", ENV):
        yield


def invoke(*args):
    return CliRunner().invoke(app, ["pipelines", *args])


def test_list_prints_the_pipelines_of_the_app(platform):
    result = invoke("list", "--app", "r1")

    assert result.exit_code == 0, result.output
    assert "ci.yml  workflow  CI" in result.output
    assert "deploy.yml" in result.output
    assert "old.yml: gone" in result.output
    assert platform.calls == [("pipelines", "p1", "d1", None, None, 1, "o1")]


def test_the_group_alone_lists_the_pipelines(platform):
    result = invoke("--app", "r1")

    assert result.exit_code == 0, result.output
    assert "ci.yml" in result.output


def test_list_needs_the_platform(local):
    result = invoke("list")

    assert result.exit_code != 0
    assert "login" in str(result.exception)


def test_runs_filter_by_status_pipeline_and_limit(platform):
    result = invoke(
        "runs",
        "--app",
        "r1",
        "--status",
        "failed",
        "--pipeline",
        "ci.yml",
        "--limit",
        "5",
    )

    assert result.exit_code == 0, result.output
    assert json.loads(result.output)["runs"][0]["number"] == 9
    assert platform.calls == [("pipelines", "p1", "d1", "ci.yml", "failure", 5, "o1")]


def test_runs_pass_an_unknown_status_word_as_it_is(platform):
    invoke("runs", "--app", "r1", "--status", "queued")

    assert platform.calls[0][4] == "queued"


def test_get_reads_one_run_by_number(platform):
    result = invoke("get", "9", "--pipeline", "ci.yml", "--app", "r1")

    assert result.exit_code == 0, result.output
    assert json.loads(result.output)["run"]["status"] == "queued"
    assert platform.calls == [("run", 9, "ci.yml")]


def test_get_without_a_number_reads_the_latest_run(platform):
    result = invoke("get", "--app", "r1")

    assert result.exit_code == 0, result.output
    assert [c[0] for c in platform.calls] == ["pipelines", "run"]
    assert platform.calls[1][1:] == (9, "ci.yml")


def test_run_is_a_dry_run_unless_yes(platform):
    result = invoke("run", "main", "--app", "r1")

    assert result.exit_code == 0, result.output
    assert "dry run" in result.output
    assert "--yes" in result.output
    assert platform.calls == []


def test_run_with_yes_starts_the_pipeline(platform):
    result = invoke("run", "main", "--yes", "--app", "r1")

    assert result.exit_code == 0, result.output
    assert "started main https://ci/7" in plain(result.output)
    assert platform.calls == [("start", "main")]


def test_run_needs_the_platform(local):
    result = invoke("run", "main", "--yes")

    assert result.exit_code != 0
    assert "login" in str(result.exception)


@pytest.mark.parametrize("verb", ["cancel", "retry"])
def test_cancel_and_retry_are_a_dry_run_unless_yes(platform, verb):
    result = invoke(verb, "9", "--app", "r1")

    assert result.exit_code == 0, result.output
    assert "dry run" in result.output
    assert "--yes" in result.output
    assert platform.calls == []


def test_cancel_with_yes_stops_the_run(platform):
    result = invoke("cancel", "9", "--pipeline", "ci.yml", "--yes", "--app", "r1")

    assert result.exit_code == 0, result.output
    assert "cancel 9" in plain(result.output)
    assert platform.calls == [("cancel", 9, "ci.yml")]


def test_retry_with_yes_runs_it_again(platform):
    result = invoke("retry", "9", "--yes", "--app", "r1")

    assert result.exit_code == 0, result.output
    assert "retry 9 https://ci/runs/9" in plain(result.output)
    assert platform.calls == [("retry", 9, "")]


@pytest.mark.parametrize("verb", ["cancel", "retry"])
def test_cancel_and_retry_need_the_platform(local, verb):
    result = invoke(verb, "9", "--yes")

    assert result.exit_code != 0
    assert "login" in str(result.exception)


def test_logs_of_the_latest_failed_run(platform):
    result = invoke("logs", "--app", "r1")

    assert result.exit_code == 0, result.output
    assert "boom" in result.output
    assert platform.calls == [
        ("pipelines", "p1", "d1", None, "failure", 1, "o1"),
        ("log", 9, "ci.yml", 0, None),
    ]


def test_logs_of_one_run_resume_at_an_offset_and_node(platform):
    result = invoke("logs", "9", "--node", "12", "--start", "5", "--app", "r1")

    assert result.exit_code == 0, result.output
    assert platform.calls == [("log", 9, "", 5, "12")]


def test_logs_tail_reads_the_end_once_and_stops(platform):
    platform.windows = [CiLogChunk(text="end\n", next_start=40, more=True)]

    result = invoke("logs", "9", "--tail", "--limit", "500", "--app", "r1")

    assert result.exit_code == 0, result.output
    assert result.stdout == "end\n"
    assert platform.calls == [("log", 9, "", 0, None), ("tail", 500)]


def test_logs_tail_then_follow_goes_on_from_the_end(platform, monkeypatch):
    monkeypatch.setattr(pipelines_cmd, "FOLLOW_SECONDS", 0)
    platform.windows = [
        CiLogChunk(text="end\n", next_start=40, more=True),
        CiLogChunk(text="more\n", next_start=45, more=False),
    ]

    result = invoke("logs", "9", "--tail", "--follow", "--app", "r1")

    assert result.stdout == "end\nmore\n"
    assert [c[3] for c in platform.calls if c[0] == "log"] == [0, 40]


def test_logs_follow_reads_until_the_run_ends(platform, monkeypatch):
    monkeypatch.setattr(pipelines_cmd, "FOLLOW_SECONDS", 0)
    platform.windows = [
        CiLogChunk(text="one\n", next_start=4, more=True),
        CiLogChunk(text="", next_start=4, more=True),
        CiLogChunk(text="two\n", next_start=8, more=False),
    ]

    result = invoke("logs", "9", "--follow", "--app", "r1")

    assert result.exit_code == 0, result.output
    assert result.stdout == "one\ntwo\n"
    assert [c[3] for c in platform.calls] == [0, 4, 4]


def test_a_window_with_more_says_where_to_resume(platform):
    platform.windows = [CiLogChunk(text="", next_start=7, more=True)]

    result = invoke("logs", "9", "--app", "r1")

    assert "--start 7" in result.output


def test_checks_read_a_ref_through_the_platform(platform):
    result = invoke("checks", "--ref", "7", "--app", "r1")

    assert result.exit_code == 0, result.output
    body = json.loads(result.output)
    assert (body["ref"], body["checks"][0]["job"]) == ("7", "12")
    assert platform.calls == [("checks", "7")]


def test_checks_need_the_platform(local):
    result = invoke("checks")

    assert result.exit_code != 0
    assert "login" in str(result.exception)


def test_the_old_ci_checks_still_works(platform):
    result = CliRunner().invoke(app, ["ci", "checks", "r1", "--ref", "7"])

    assert result.exit_code == 0, result.output
    assert "`ci` is now `pipelines`" in result.output
    assert platform.calls == [("checks", "7")]


def test_queue_reads_the_app_ci_queue(platform):
    result = invoke("queue", "--app", "r1")

    assert result.exit_code == 0, result.output
    assert json.loads(result.output)["kind"] == "jenkins"
    assert platform.calls == [("queue",)]


def test_without_a_login_the_only_installed_ci_answers(local):
    runs = invoke("runs", "--pipeline", "team/app")
    one = invoke("get", "7", "--pipeline", "team/app")
    queue = invoke("queue")

    assert [r["number"] for r in json.loads(runs.output)] == [7, 6]
    assert json.loads(one.output)["causes"][0]["user"] == "ana"
    assert json.loads(queue.output)[0]["job"] == "team/app"


def test_local_runs_filter_by_the_lifecycle_status(local):
    kept = invoke("runs", "--pipeline", "team/app", "--status", "succeeded")
    dropped = invoke("runs", "--pipeline", "team/app", "--status", "failed")

    assert len(json.loads(kept.output)) == 2
    assert json.loads(dropped.output) == []


def test_local_logs_follow_until_the_run_ends(local, monkeypatch):
    monkeypatch.setattr(pipelines_cmd, "FOLLOW_SECONDS", 0)

    result = invoke("logs", "7", "--pipeline", "team/app", "--follow")

    assert (result.exit_code, result.stdout) == (0, "one\ntwo\n")


def plain(text: str) -> str:
    return " ".join(re.sub(r"\x1b\[[0-9;]*m|[│╭╮╰╯─]", " ", text).split())


def test_local_commands_name_what_they_lack(local):
    runs = invoke("runs")
    logs = invoke("logs", "--pipeline", "team/app")

    assert runs.exit_code != 0
    assert "name the pipeline" in plain(runs.output)
    assert logs.exit_code != 0
    assert "run number" in plain(logs.output)


def test_several_installed_servers_without_settings_name_the_missing_variables():
    class Other(Server):
        name = "beta_ci"

    with (
        mock.patch(
            "action_platform.core.module.load_ci_runners",
            return_value={"acme_ci": Server, "beta_ci": Other},
        ),
        mock.patch.dict("os.environ", KEPT, clear=True),
        pytest.raises(ConfigError, match="AP_ACME_CI_URL, AP_BETA_CI_URL"),
    ):
        ci.automatic()


def test_the_configured_one_of_several_is_chosen():
    class Other(Server):
        name = "beta_ci"

    with (
        mock.patch(
            "action_platform.core.module.load_ci_runners",
            return_value={"acme_ci": Server, "beta_ci": Other},
        ),
        mock.patch.dict(
            "os.environ", {**KEPT, "AP_BETA_CI_URL": "https://beta"}, clear=True
        ),
    ):
        assert isinstance(ci.automatic(), Other)


def test_two_configured_servers_ask_to_unset_one():
    class Other(Server):
        name = "beta_ci"

    env = {"AP_ACME_CI_URL": "https://a", "AP_BETA_CI_URL": "https://b"}

    with (
        mock.patch(
            "action_platform.core.module.load_ci_runners",
            return_value={"acme_ci": Server, "beta_ci": Other},
        ),
        mock.patch.dict("os.environ", env, clear=True),
        pytest.raises(ConfigError, match="several CI servers"),
    ):
        ci.automatic()


def test_no_server_installed_says_so():
    with (
        mock.patch("action_platform.core.module.load_ci_runners", return_value={}),
        pytest.raises(ConfigError, match="no CI server plugin"),
    ):
        ci.automatic()


def test_no_new_command_takes_a_kind_or_a_connection():
    group = get_command(pipelines_cmd.app)

    for name, command in group.commands.items():
        params = {opt for p in command.params for opt in p.opts}

        assert not {"--kind", "--provider", "--ci-host", "--job"} & params, name


def test_the_commands_are_the_declared_verbs():
    names = {c.name for c in pipelines_cmd.app.registered_commands}

    assert names == {
        "list",
        "get",
        "runs",
        "run",
        "cancel",
        "retry",
        "logs",
        "queue",
        "checks",
    }
    assert names <= set(SPEC["pipelines"])


def test_ci_is_hidden_and_pipelines_is_not():
    hidden = {g.name: g.hidden for g in app.registered_groups}

    assert hidden["ci"] is True
    assert not hidden["pipelines"]


def test_the_old_ci_group_still_runs_with_its_flags_and_says_it_moved():
    with plugged(), mock.patch.dict("os.environ", ENV):
        result = CliRunner().invoke(
            app, ["ci", "runs", "team/app", "--limit", "1", "--kind", "acme_ci"]
        )

    assert result.exit_code == 0, result.output
    assert GONE in result.output
    assert "`ci` is now `pipelines`" in result.output
    assert "7" in result.output


def test_the_old_ci_log_follow_still_works():
    with plugged(), mock.patch.dict("os.environ", ENV):
        result = CliRunner().invoke(
            app, ["ci", "log", "team/app", "7", "--kind", "acme_ci", "-f"]
        )

    assert result.exit_code == 0, result.output
    assert "one\ntwo\n" in result.stdout
