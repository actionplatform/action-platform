"""The CLI groups named after a resource offer only verbs the catalog declares."""

from __future__ import annotations

import pytest
from typer.testing import CliRunner

from action_platform.cli.setup import app
from action_platform.core.operations import (
    LEGACY_CLI,
    LEGACY_CLI_GROUPS,
    NESTED,
    RESOURCES,
    SPEC,
)

OLD = {tuple(old.split()): new for new, olds in LEGACY_CLI.items() for old in olds}

LEGACY = {path: new for path, new in OLD.items() if len(path) == 2}

BARE = {path[0] for path in OLD if len(path) == 1}


def verbs(group) -> set[str]:
    return {
        c.name or c.callback.__name__ for c in group.typer_instance.registered_commands
    }


@pytest.mark.parametrize("resource", RESOURCES)
def test_a_resource_group_offers_only_declared_verbs(resource):
    groups = {g.name: g for g in app.registered_groups}
    name = resource.replace("_", "-")

    if name not in groups:
        pytest.skip(f"{resource} is not migrated yet")

    kept = {verb for (group, verb) in LEGACY if group == name}

    assert verbs(groups[name]) <= set(SPEC[resource]) | kept


@pytest.mark.parametrize(
    ("parent", "resource"),
    [(p, r) for p, resources in NESTED.items() for r in resources],
)
def test_a_nested_resource_group_offers_its_declared_verbs(parent, resource):
    groups = {g.name: g for g in app.registered_groups}

    if parent not in groups:
        pytest.skip(f"{parent} is not a CLI group")

    nested = {g.name: g for g in groups[parent].typer_instance.registered_groups}

    if resource not in nested:
        pytest.skip(f"{parent} {resource} is not a CLI group")

    assert verbs(nested[resource]) == set(NESTED[parent][resource])


def test_every_old_command_still_runs():
    groups = {g.name: g for g in app.registered_groups}

    for group, verb in LEGACY:
        assert verb in verbs(groups[group]), f"{group} {verb}"


def test_every_old_bare_command_and_group_is_registered_hidden():
    commands = {c.name: c for c in app.registered_commands}
    groups = {g.name: g for g in app.registered_groups}

    for name in BARE:
        assert commands[name].hidden, name

    for name in LEGACY_CLI_GROUPS:
        assert groups[name].hidden, name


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
