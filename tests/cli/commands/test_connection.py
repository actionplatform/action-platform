from __future__ import annotations

import json

from typer.testing import CliRunner

from action_platform.cli.commands import connection
from action_platform.remote import client
from action_platform.remote.schemas import ConnectionResult
from tests.support import TempCase


class Platform:
    def __init__(self, status: str) -> None:
        self.status = status
        self.calls: list[tuple] = []

    def test_connection(self, plugin, organization=None):
        self.calls.append((plugin, organization))

        return ConnectionResult(
            plugin=plugin,
            status=self.status,
            detail="401 Unauthorized",
            facts={"url": "https://dok.test"},
        )


class ConnectionCommandTest(TempCase):
    def run_with(self, status: str, *args: str):
        self.platform = Platform(status)
        self.patch(
            client.Remote, "from_credentials", classmethod(lambda cls: self.platform)
        )

        return CliRunner().invoke(connection.app, ["test", *args])

    def test_a_connected_check_prints_its_answer(self):
        result = self.run_with("connected", "dokploy", "--organization", "acme")

        self.assertEqual(result.exit_code, 0, result.output)
        self.assertEqual(json.loads(result.output)["status"], "connected")
        self.assertEqual(self.platform.calls, [("dokploy", "acme")])

    def test_a_failed_check_exits_1_with_detail_and_facts(self):
        result = self.run_with("unauthorized", "dokploy")

        body = json.loads(result.output)
        self.assertEqual(result.exit_code, 1)
        self.assertEqual(body["detail"], "401 Unauthorized")
        self.assertEqual(body["facts"], {"url": "https://dok.test"})
        self.assertEqual(self.platform.calls, [("dokploy", None)])
