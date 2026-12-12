"""`action-platform releases <verb>`: the verbs, the dry run unless --yes, and the old names that still work."""

from __future__ import annotations

import json
import re
from types import SimpleNamespace

import pytest
from typer.testing import CliRunner

from action_platform.cli.commands import deploy as deploy_cmd, release as release_cmd
from action_platform.cli.setup import app
from action_platform.remote import client
from action_platform.remote.schemas import (
    JobQueued,
    ProjectRow,
    ReadinessRow,
    ReleaseNotes,
    ReleasePreview,
    ReleaseRow,
)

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
        self.notes: list[tuple] = []
        self.listed: list[str] = []
        self.answer = ReleaseNotes(
            job_id="job-secret",
            tag="v1.4.0",
            status="done",
            body="Faster checkout",
            url="https://host/releases/v1.4.0",
        )

    def projects(self, organization=None):
        return [PROJECT]

    def releases(self, id):
        self.listed.append(id)

        return [
            ReleaseRow(
                tag="v1.4.0",
                version="1.4.0",
                date="2026-12-01",
                sha="abcdef123456",
                latest=True,
            ),
            ReleaseRow(tag="web/v2.0.0-rc.1", version="2.0.0-rc.1", prerelease=True),
        ]

    def release_notes(self, project, app, tag, dry_run, job, organization):
        self.notes.append((project, app, tag, dry_run, job, organization))

        return self.answer.model_copy(update={"dry_run": dry_run})


class Link:
    server = "https://p.example"

    def __init__(self, answer=None) -> None:
        self.sent: list[tuple] = []
        self.answer = answer or ReleasePreview(
            current="1.3.0",
            next="1.4.0",
            changelog="",
            dry_run=True,
            steps=["bump", "tag"],
        )

    def release(self, level, dry_run, component=None):
        self.sent.append((level, dry_run, component))

        return self.answer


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
    monkeypatch.setattr(release_cmd, "linked", lambda cwd: found)

    return found


@pytest.fixture
def here(monkeypatch):
    ran: list[dict] = []
    monkeypatch.setattr(release_cmd, "linked", lambda cwd: None)
    context = SimpleNamespace(
        steps=["bump"], pull_request=None, warnings=[], next_version="1.4.0"
    )

    def release(**kwargs):
        ran.append(kwargs)

        return context

    monkeypatch.setattr(
        release_cmd, "project", lambda: SimpleNamespace(release=release)
    )

    return ran


def squeezed(text: str) -> str:
    bare = re.sub(r"\x1b\[[0-9;]*m", "", text)

    return " ".join(re.sub(r"[│╭╮╰╯─]", " ", bare).split())


def run(*args: str):
    return CliRunner(mix_stderr=False).invoke(app, list(args))


def test_create_on_the_platform_is_a_dry_run_unless_yes(link):
    dry = run("releases", "create", "minor")
    real = run("releases", "create", "minor", "--yes")

    assert (dry.exit_code, real.exit_code) == (0, 0)
    assert link.sent == [("minor", True, None), ("minor", False, None)]
    assert "run again with --yes to release" in dry.stdout
    assert "run again with --yes" not in real.stdout


def test_create_takes_dry_run_as_the_default_said_out_loud(link):
    result = run("releases", "create", "minor", "--dry-run")

    assert result.exit_code == 0
    assert link.sent == [("minor", True, None)]


def test_create_refuses_dry_run_with_yes_and_releases_nothing(link, here):
    result = run("releases", "create", "minor", "--dry-run", "--yes")

    assert result.exit_code == 2
    assert "--dry-run and --yes are opposites" in squeezed(result.stderr)
    assert link.sent == [] and here == []


def test_create_here_is_a_dry_run_unless_yes(here):
    dry = run("releases", "create", "minor", "--component", "web")
    real = run("releases", "create", "minor", "--rc", "--yes")

    assert (dry.exit_code, real.exit_code) == (0, 0)
    assert [(k["level"], k["dry_run"]) for k in here] == [
        ("minor", True),
        ("minor", False),
    ]
    assert here[0]["component"] == "web"
    assert here[1]["prerelease"] is True


def test_create_defaults_to_a_patch(link):
    run("releases", "create")

    assert link.sent == [("patch", True, None)]


def test_the_release_alias_still_releases_for_real_and_says_the_new_name(here):
    result = run("release", "minor")

    assert result.exit_code == 0
    assert [(k["level"], k["dry_run"]) for k in here] == [("minor", False)]
    assert "`release` is now `releases create`" in result.stderr
    assert GONE in result.stderr
    assert "run again with --yes" not in result.stdout


def test_the_release_alias_keeps_dry_run_and_the_platform_path(link):
    result = run("release", "major", "--dry-run", "-c", "web")

    assert result.exit_code == 0
    assert link.sent == [("major", True, "web")]


def test_the_release_alias_without_flags_releases_on_the_platform(link):
    run("release")

    assert link.sent == [("patch", False, None)]


def test_a_queued_release_never_prints_the_job(monkeypatch):
    queued = Link(JobQueued(job="job-secret", poll="x", status="queued"))
    monkeypatch.setattr(release_cmd, "linked", lambda cwd: queued)

    result = run("releases", "create", "--yes")

    assert result.exit_code == 0
    assert "job-secret" not in result.stdout + result.stderr


def test_list_prints_the_releases_of_the_app(platform):
    result = run("releases", "list", "--app", "r1")

    assert result.exit_code == 0
    assert platform.listed == ["d1"]
    assert "v1.4.0  2026-12-01  abcdef12  (latest)" in result.stdout
    assert "web/v2.0.0-rc.1" in result.stdout
    assert "(pre-release)" in result.stdout


def test_bare_releases_is_the_list(platform):
    bare = run("releases", "--app", "r1")
    listed = run("releases", "list", "--app", "r1")

    assert bare.exit_code == 0
    assert bare.stdout == listed.stdout


def test_get_takes_a_version_or_a_tag(platform):
    bare = run("releases", "get", "1.4.0", "--app", "r1")
    tag = run("releases", "get", "web/v2.0.0-rc.1", "--app", "r1")

    assert json.loads(bare.stdout)["tag"] == "v1.4.0"
    assert json.loads(tag.stdout)["prerelease"] is True


def test_get_an_unknown_release_fails_with_the_reason(platform):
    result = run("releases", "get", "9.9.9", "--app", "r1")

    assert result.exit_code != 0
    assert "no release '9.9.9'" in str(result.exception)


def test_notes_are_a_dry_run_unless_yes(platform):
    dry = run("releases", "notes", "v1.4.0", "--app", "r1")
    real = run("releases", "notes", "v1.4.0", "--yes", "--app", "r1")

    assert (dry.exit_code, real.exit_code) == (0, 0)
    assert [n[3] for n in platform.notes] == [True, False]
    assert platform.notes[0][:3] == ("p1", "d1", "v1.4.0")
    assert run("releases", "notes", "1.4.0", "--app", "r1").exit_code == 0
    assert platform.notes[-1][2] == "v1.4.0"
    assert platform.notes[0][5] == "o1"
    assert "Faster checkout" in dry.stdout
    assert "run again with --yes to write them" in dry.stdout
    assert "written: https://host/releases/v1.4.0" in real.stdout
    assert "job-secret" not in dry.stdout + real.stdout


def test_notes_still_being_written_say_so_without_the_job(platform):
    platform.answer = ReleaseNotes(job_id="job-secret", tag="v1.4.0", status="running")

    result = run("releases", "notes", "v1.4.0", "--app", "r1")

    assert result.exit_code == 0
    assert "still being written (running)" in result.stdout
    assert "job-secret" not in result.stdout


def test_readiness_is_the_same_command_under_both_names(monkeypatch):
    rows = [ReadinessRow(stage="prod", status="done", verdict="ok", checks=[])]
    hosted = SimpleNamespace(
        server="s", app=SimpleNamespace(name="orders"), readiness=lambda v, s: rows
    )
    monkeypatch.setattr(deploy_cmd, "app_link", lambda ref: hosted)

    new = run("releases", "readiness", "--app", "orders", "--version", "1.4.0")
    old = run("readiness", "--app", "orders", "--version", "1.4.0")
    deployments = run(
        "deployments", "readiness", "--app", "orders", "--version", "1.4.0"
    )

    assert (new.exit_code, old.exit_code, deployments.exit_code) == (0, 0, 0)
    assert new.stdout == old.stdout == deployments.stdout
    assert new.stderr == ""
    assert "`readiness` is now `releases readiness`" in old.stderr
    assert GONE in old.stderr


def test_the_old_release_and_readiness_stay_out_of_the_help():
    hidden = {c.name: c.hidden for c in app.registered_commands}
    groups = {g.name: g.hidden for g in app.registered_groups}

    assert groups["releases"] is not True
    assert hidden["release"] is True
    assert hidden["readiness"] is True
