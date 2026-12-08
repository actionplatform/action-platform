"""The CLI groups named after a resource offer only verbs the catalog declares."""

from __future__ import annotations

import pytest
from typer.testing import CliRunner

from action_platform.cli.setup import app
from action_platform.core.operations import RESOURCES, SPEC

PENDING = {"deployments": {"migrate-name"}}


def verbs(group) -> set[str]:
    return {
        c.name or c.callback.__name__ for c in group.typer_instance.registered_commands
    }


@pytest.mark.parametrize("resource", RESOURCES)
def test_a_resource_group_offers_only_declared_verbs(resource):
    groups = {g.name: g for g in app.registered_groups}

    if resource not in groups:
        pytest.skip(f"{resource} is not migrated yet")

    assert verbs(groups[resource]) <= set(SPEC[resource]) | PENDING.get(resource, set())


def test_scopes_list_runs_from_the_group_and_from_the_bare_name(tmp_path, monkeypatch):
    (tmp_path / "platform.toml").write_text(
        '[project]\nname = "x"\n\n[[scopes]]\nname = "prod"\nkind = "web"\ncriticality = "high"\n',
        encoding="utf-8",
    )
    monkeypatch.chdir(tmp_path)
    runner = CliRunner()

    bare = runner.invoke(app, ["scopes"])
    listed = runner.invoke(app, ["scopes", "list"])

    assert bare.exit_code == 0 and listed.exit_code == 0
    assert "prod" in bare.output
    assert bare.output == listed.output
