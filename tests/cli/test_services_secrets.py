"""`services secrets` in the CLI and the MCP: names or ids, scopes kept or replaced, the old `secrets` names, and never a value back."""

from __future__ import annotations

import asyncio
import json
from types import SimpleNamespace
from typing import Any

import pytest
from typer.testing import CliRunner

from action_platform.cli.commands import services as services_cmd
from action_platform.cli.setup import app
from action_platform.remote.resources.secrets import SecretsAPI
from action_platform.remote.schemas import SecretRow, Secrets
from tests.mcp.support import HAS_MCP

VALUE = "s3cr3t-value"
WHEN = "2026-12-01T10:00:00Z"


def row(id: str, name: str, *scopes: str) -> SecretRow:
    return SecretRow(
        id=id,
        name=name,
        version=1,
        scopes=[
            {
                "scope": s,
                "state": "applied",
                "version": 1,
                "error": "",
                "updated_at": WHEN,
            }
            for s in scopes
        ],
        created_by="ana",
        updated_by="ana",
        created_at=WHEN,
        updated_at=WHEN,
    )


class FakeSecrets:
    find_secret = SecretsAPI.find_secret

    def __init__(self, *rows: SecretRow) -> None:
        self.rows = list(rows)
        self.calls: list[tuple[str, tuple]] = []

    def secrets(self, project_id: str, app_id: str) -> Secrets:
        return Secrets(items=self.rows)

    def get_secret(self, project_id: str, app_id: str, secret_id: str) -> SecretRow:
        self.calls.append(("get", (secret_id,)))

        return next(r for r in self.rows if r.id == secret_id)

    def create_secret(self, project_id, app_id, name, value, scopes) -> SecretRow:
        self.calls.append(("create", (name, value, scopes)))

        return row("new", name, *scopes)

    def overwrite_secret(self, project_id, app_id, secret_id, value, scopes=None):
        self.calls.append(("overwrite", (secret_id, value, scopes)))

        return row(secret_id, "X", *(scopes or ["dev"]))

    def retry_secret(self, project_id, app_id, secret_id, scope, value=None):
        self.calls.append(("retry", (secret_id, scope, value)))

        return row(secret_id, "X", scope)

    def delete_secret(self, project_id, app_id, secret_id) -> None:
        self.calls.append(("delete", (secret_id,)))


@pytest.fixture
def fake(monkeypatch) -> FakeSecrets:
    remote = FakeSecrets(
        row("s1", "DB_URL", "dev", "prod"), row("s2", "API_KEY", "dev")
    )
    monkeypatch.setattr(
        services_cmd.deploy_cmd,
        "_remote_app",
        lambda app_: (remote, SimpleNamespace(id="p1"), SimpleNamespace(id="a1")),
    )

    return remote


def run(*args: str, input: str | None = None):
    return CliRunner().invoke(app, list(args), input=input)


def test_create_refuses_a_name_the_app_has(fake):
    result = run(
        "services",
        "secrets",
        "create",
        "DB_URL",
        "--scope",
        "dev",
        "--stdin",
        input=VALUE,
    )

    assert result.exit_code != 0
    assert "already exists" in result.output
    assert not fake.calls


def test_create_reads_the_value_from_stdin(fake):
    result = run(
        "services",
        "secrets",
        "create",
        "NEW",
        "-s",
        "dev",
        "-s",
        "prod",
        "--stdin",
        input=VALUE + "\n",
    )

    assert result.exit_code == 0, result.output
    assert fake.calls == [("create", ("NEW", VALUE, ["dev", "prod"]))]
    assert VALUE not in result.output


def test_create_reads_the_value_from_a_file(fake, tmp_path):
    path = tmp_path / "value"
    path.write_text(VALUE + "\n", encoding="utf-8")
    result = run(
        "services", "secrets", "create", "NEW", "-s", "dev", "--file", str(path)
    )

    assert result.exit_code == 0, result.output
    assert fake.calls == [("create", ("NEW", VALUE, ["dev"]))]


def test_create_prompts_for_the_value_hidden(fake):
    result = run(
        "services", "secrets", "create", "NEW", "-s", "dev", input=VALUE + "\n"
    )

    assert result.exit_code == 0, result.output
    assert fake.calls == [("create", ("NEW", VALUE, ["dev"]))]
    assert VALUE not in result.output


def test_update_by_name_keeps_the_scopes(fake):
    result = run("services", "secrets", "update", "DB_URL", "--stdin", input=VALUE)

    assert result.exit_code == 0, result.output
    assert fake.calls == [("overwrite", ("s1", VALUE, ["dev", "prod"]))]


def test_update_by_id(fake):
    result = run("services", "secrets", "update", "s2", "--stdin", input=VALUE)

    assert result.exit_code == 0, result.output
    assert fake.calls == [("overwrite", ("s2", VALUE, ["dev"]))]


def test_update_dropping_a_scope_is_a_dry_run_without_yes(fake):
    result = run(
        "services", "secrets", "update", "DB_URL", "-s", "prod", "--stdin", input=VALUE
    )

    assert result.exit_code == 0, result.output
    assert "dev" in result.output and "dry run" in result.output
    assert not fake.calls


def test_update_dropping_a_scope_runs_with_yes(fake):
    result = run(
        "services",
        "secrets",
        "update",
        "DB_URL",
        "-s",
        "prod",
        "--yes",
        "--stdin",
        input=VALUE,
    )

    assert result.exit_code == 0, result.output
    assert fake.calls == [("overwrite", ("s1", VALUE, ["prod"]))]


def test_a_name_several_secrets_hold_asks_for_the_id(fake):
    fake.rows.append(row("s3", "DB_URL", "qa"))
    result = run("services", "secrets", "update", "DB_URL", "--stdin", input=VALUE)

    assert result.exit_code != 0
    assert "s1" in str(result.exception) and "s3" in str(result.exception)


def test_get_shows_the_states_and_no_value(fake):
    result = run("services", "secrets", "get", "DB_URL")

    assert result.exit_code == 0, result.output
    assert "dev applied" in result.output
    assert fake.calls == [("get", ("s1",))]


def test_delete_and_retry_take_a_name(fake):
    assert run("services", "secrets", "delete", "API_KEY", "--yes").exit_code == 0
    assert run("services", "secrets", "retry", "DB_URL", "prod").exit_code == 0
    assert fake.calls == [("delete", ("s2",)), ("retry", ("s1", "prod", None))]


def test_the_old_set_creates_then_updates(fake):
    created = run("secrets", "set", "NEW", "-s", "dev", "--stdin", input=VALUE)
    updated = run("secrets", "set", "DB_URL", "--stdin", input=VALUE)

    assert created.exit_code == 0 and updated.exit_code == 0
    assert fake.calls == [
        ("create", ("NEW", VALUE, ["dev"])),
        ("overwrite", ("s1", VALUE, None)),
    ]
    assert "services secrets create" in created.output


def test_the_old_list_still_runs(fake):
    result = run("secrets", "list")

    assert result.exit_code == 0
    assert "DB_URL" in result.output
    assert "services secrets list" in result.output


@pytest.fixture
def mcp(fake, monkeypatch):
    if not HAS_MCP:
        pytest.skip("mcp is not installed")

    from action_platform.mcp.server import MCPServer
    from action_platform.mcp.tools.remote import secrets as tools

    monkeypatch.setattr(
        tools,
        "app_in_project",
        lambda remote, app: (SimpleNamespace(id="p1"), SimpleNamespace(id="a1")),
    )
    server = MCPServer("action-platform")
    tools.register(server, fake)

    def call(tool: str, args: dict[str, Any]) -> Any:
        result = asyncio.run(server.call_tool(tool, args))

        if result.structured_content:
            return result.structured_content.get("result", result.structured_content)

        return json.loads(result.content[0].text)

    return call


def test_mcp_create_refuses_a_name_the_app_has(fake, mcp):
    with pytest.raises(Exception, match="already exists"):
        mcp(
            "services_secrets_create",
            {"app": "a", "name": "DB_URL", "value": VALUE, "scopes": ["dev"]},
        )

    assert not fake.calls


def test_mcp_update_by_name_keeps_the_scopes(fake, mcp):
    answer = mcp(
        "services_secrets_update", {"app": "a", "secret": "DB_URL", "value": VALUE}
    )

    assert fake.calls == [("overwrite", ("s1", VALUE, ["dev", "prod"]))]
    assert VALUE not in json.dumps(answer)


def test_mcp_get_and_delete_take_a_name(fake, mcp):
    got = mcp("services_secrets_get", {"app": "a", "secret": "API_KEY"})
    deleted = mcp("services_secrets_delete", {"app": "a", "secret": "API_KEY"})

    assert got["id"] == "s2"
    assert deleted == {"deleted": "s2"}


def test_mcp_old_set_creates_then_updates(fake, mcp):
    mcp("secrets_set", {"app": "a", "name": "NEW", "value": VALUE, "scopes": ["dev"]})
    mcp("secrets_set", {"app": "a", "name": "DB_URL", "value": VALUE})

    assert fake.calls == [
        ("create", ("NEW", VALUE, ["dev"])),
        ("overwrite", ("s1", VALUE, None)),
    ]
