"""`action-platform scopes <verb>`: read here or on the platform, change the platform only, dry run unless --yes."""

from __future__ import annotations

import json

import pytest
from typer.testing import CliRunner

from action_platform.cli.setup import app
from action_platform.remote import client
from action_platform.remote.schemas import ApprovalHeld, ProjectRow, Scopes

PROJECT = ProjectRow(
    id="p1",
    name="Shop",
    slug="shop",
    organization={"id": "o1", "name": "Acme"},
    apps=[{"id": "d1", "name": "orders", "registry_id": "r1"}],
)
TOML = (
    '[project]\nname = "orders"\n\n'
    '[[scopes]]\nname = "dev"\nkind = "web"\ncriticality = "test"\n\n'
    '[[scopes]]\nname = "prod"\nkind = "job"\ncriticality = "high"\n'
)


class Platform:
    def __init__(self) -> None:
        self.sent: list[tuple] = []
        self.held = False

    def projects(self, organization=None):
        return [PROJECT]

    def scopes(self, project, app, organization=None):
        return Scopes(
            items=[
                {
                    "id": "s1",
                    "name": "staging",
                    "kind": "web",
                    "criticality": "medium",
                    "created_at": "2026-12-01T00:00:00",
                }
            ],
            kinds=["web"],
            criticalities=["medium"],
        )

    def _answer(self, project, app, organization):
        if self.held:
            return ApprovalHeld(approval="ap1", message="waiting for approval: ap1")

        return self.scopes(project, app, organization)

    def create_scope(self, project, app, body, organization=None):
        self.sent.append(("create", project, app, body, organization))

        return self._answer(project, app, organization)

    def update_scope(self, project, app, name, body, organization=None):
        self.sent.append(("update", project, app, name, body, organization))

        return self._answer(project, app, organization)

    def delete_scope(self, project, app, name, organization=None):
        self.sent.append(("delete", project, app, name, organization))

        return self._answer(project, app, organization)


@pytest.fixture
def platform(monkeypatch, tmp_path):
    (tmp_path / "platform.toml").write_text(TOML, encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    found = Platform()
    monkeypatch.setattr(
        client.Remote, "from_credentials", classmethod(lambda cls: found)
    )

    return found


def run(*args: str):
    return CliRunner(mix_stderr=False).invoke(app, list(args))


def test_the_group_offers_the_five_verbs_and_no_platform_toml_editing():
    group = next(g for g in app.registered_groups if g.name == "scopes")
    commands = {c.name for c in group.typer_instance.registered_commands}

    assert commands == {"list", "get", "create", "update", "delete"}


def test_list_reads_platform_toml_without_app(platform):
    result = run("scopes", "list")

    assert result.exit_code == 0
    assert "dev web test" in result.stdout
    assert "prod job high" in result.stdout
    assert "staging" not in result.stdout


def test_list_with_app_reads_the_platform(platform):
    result = run("scopes", "list", "--app", "r1")
    bare = run("scopes", "--app", "r1")

    assert result.exit_code == 0
    assert "staging web medium" in result.stdout
    assert "prod" not in result.stdout
    assert bare.stdout == result.stdout


def test_get_reads_one_scope_of_platform_toml(platform):
    result = run("scopes", "get", "prod")

    assert result.exit_code == 0
    assert json.loads(result.stdout) == {
        "name": "prod",
        "kind": "job",
        "criticality": "high",
    }


def test_get_with_app_reads_one_scope_of_the_platform(platform):
    result = run("scopes", "get", "staging", "--app", "r1")

    assert result.exit_code == 0
    assert json.loads(result.stdout)["id"] == "s1"


def test_get_refuses_an_unknown_scope_here_and_on_the_platform(platform):
    here = run("scopes", "get", "nope")
    there = run("scopes", "get", "nope", "--app", "r1")

    assert here.exit_code != 0 and there.exit_code != 0
    assert "no scope 'nope'" in str(here.exception)
    assert "no scope 'nope'" in str(there.exception)


def test_create_is_a_dry_run_unless_yes(platform):
    dry = run("scopes", "create", "qa", "--kind", "job", "--criticality", "high")

    assert dry.exit_code == 0
    assert platform.sent == []
    assert "would create scope qa" in dry.stdout
    assert "run again with --yes" in dry.stdout

    real = run(
        "scopes", "create", "qa", "--kind", "job", "--criticality", "high", "--yes"
    )

    assert real.exit_code == 0
    assert platform.sent == [
        (
            "create",
            "p1",
            "d1",
            {"name": "qa", "criticality": "high", "kind": "job"},
            "o1",
        )
    ]
    assert "run again with --yes" not in real.stdout


def test_create_names_only_what_was_given(platform):
    run("scopes", "create", "qa", "--yes", "--app", "orders")

    assert platform.sent[0][3] == {"name": "qa", "criticality": "low"}


def test_create_refuses_an_existing_scope_and_a_bad_value(platform):
    existing = run("scopes", "create", "staging", "--yes")
    bad = run("scopes", "create", "qa", "--criticality", "huge", "--yes")

    assert existing.exit_code != 0 and bad.exit_code != 0
    assert platform.sent == []


def test_update_is_a_dry_run_unless_yes(platform):
    dry = run("scopes", "update", "staging", "--criticality", "critical")

    assert dry.exit_code == 0
    assert platform.sent == []
    assert "  criticality medium -> critical" in dry.stdout
    assert "  kind web -> web" in dry.stdout

    real = run("scopes", "update", "staging", "--criticality", "critical", "--yes")

    assert real.exit_code == 0
    assert platform.sent == [
        (
            "update",
            "p1",
            "d1",
            "staging",
            {"name": "staging", "kind": "web", "criticality": "critical"},
            "o1",
        )
    ]


def test_update_needs_something_to_change_and_a_known_scope(platform):
    nothing = run("scopes", "update", "staging", "--yes")
    unknown = run("scopes", "update", "nope", "--kind", "job", "--yes")

    assert nothing.exit_code != 0 and unknown.exit_code != 0
    assert platform.sent == []


def test_delete_is_a_dry_run_unless_yes(platform):
    dry = run("scopes", "delete", "staging")

    assert dry.exit_code == 0
    assert platform.sent == []
    assert "would delete scope staging" in dry.stdout
    assert "run again with --yes" in dry.stdout

    real = run("scopes", "delete", "staging", "--yes")

    assert real.exit_code == 0
    assert platform.sent == [("delete", "p1", "d1", "staging", "o1")]


def test_delete_refuses_an_unknown_scope(platform):
    result = run("scopes", "delete", "nope", "--yes")

    assert result.exit_code != 0
    assert platform.sent == []


def test_a_held_change_prints_the_approval_message(platform):
    platform.held = True

    result = run("scopes", "delete", "staging", "--yes")

    assert result.exit_code == 0
    assert "waiting for approval: ap1" in result.stdout


def test_the_write_verbs_say_platform_toml_is_not_edited():
    group = next(g for g in app.registered_groups if g.name == "scopes")
    helps = {
        c.name: c.callback.__doc__
        for c in group.typer_instance.registered_commands
        if c.name in {"create", "update", "delete"}
    }

    assert all("platform.toml is not edited" in doc for doc in helps.values())
