"""Runtime tokens under `services secrets tokens`, the policy under `secrets policy`, and the old `secrets` names that keep running."""

from __future__ import annotations

from types import SimpleNamespace

import pytest
from typer.testing import CliRunner

from action_platform.cli.commands import (
    secrets as secrets_cmd,
    services as services_cmd,
)
from action_platform.cli.setup import app
from action_platform.remote.schemas import SecretPolicy


class FakeRemote:
    def __init__(self) -> None:
        self.calls: list[tuple[str, tuple]] = []
        self.max_days: int | None = 90

    def runtime_tokens(self, project_id, app_id):
        self.calls.append(("list", ()))

        return SimpleNamespace(items=[])

    def revoke_runtime_token(self, project_id, app_id, token) -> None:
        self.calls.append(("revoke", (token,)))

    def secret_policy(self) -> SecretPolicy:
        return SecretPolicy(runtime_token_max_days=self.max_days)

    def set_secret_policy(self, days) -> SecretPolicy:
        self.calls.append(("cap", (days,)))

        return SecretPolicy(runtime_token_max_days=days)


@pytest.fixture
def fake(monkeypatch) -> FakeRemote:
    remote = FakeRemote()
    monkeypatch.setattr(
        services_cmd.deploy_cmd,
        "_remote_app",
        lambda app_: (remote, SimpleNamespace(id="p1"), SimpleNamespace(id="a1")),
    )
    monkeypatch.setattr(
        secrets_cmd.Remote, "from_credentials", classmethod(lambda cls: remote)
    )

    return remote


def run(*args: str):
    return CliRunner().invoke(app, list(args))


def test_tokens_list_runs_from_the_nested_group_and_from_the_old_name(fake):
    new = run("services", "secrets", "tokens", "list")
    old = run("secrets", "tokens")

    assert new.exit_code == 0, new.output
    assert old.exit_code == 0, old.output
    assert fake.calls == [("list", ()), ("list", ())]
    assert "services secrets tokens list" in old.output
    assert "services secrets tokens list" not in new.output


def test_tokens_delete_is_a_dry_run_until_yes_and_revoke_still_runs(fake):
    dry = run("services", "secrets", "tokens", "delete", "t1")
    done = run("secrets", "revoke", "t1", "--yes")

    assert dry.exit_code == 0 and "dry run" in dry.output
    assert done.exit_code == 0, done.output
    assert fake.calls == [("revoke", ("t1",))]
    assert "services secrets tokens delete" in done.output


def test_the_policy_reads_from_get_and_from_the_bare_group(fake):
    got = run("secrets", "policy", "get")
    bare = run("secrets", "policy")

    assert got.exit_code == 0 and "90 days" in got.output
    assert bare.exit_code == 0 and "90 days" in bare.output
    assert "secrets policy get" in bare.output


def test_the_policy_updates_from_update_and_from_cap(fake):
    new = run("secrets", "policy", "update", "30", "--yes")
    old = run("secrets", "cap", "45", "--yes")

    assert new.exit_code == 0, new.output
    assert old.exit_code == 0, old.output
    assert fake.calls == [("cap", (30,)), ("cap", (45,))]
    assert "secrets policy update" in old.output
