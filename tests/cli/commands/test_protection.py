from __future__ import annotations

import json

from typer.testing import CliRunner

from action_platform.cli.commands import protection
from action_platform.remote import client, schemas
from tests.support import TempCase


class Defaults:
    def __init__(self) -> None:
        self.calls: list[tuple] = []

    def protection_default(self, organization=None):
        self.calls.append(("read", organization))

        return schemas.ProtectionDefault(enforce=True)

    def set_protection_default(self, enforce, organization=None):
        self.calls.append(("set", enforce, organization))

        return schemas.ProtectionDefault(enforce=enforce)


class ProtectionDefaultCommandTest(TempCase):
    def test_the_default_is_read_without_a_flag(self):
        fake = Defaults()
        self.patch(client.Remote, "from_credentials", classmethod(lambda cls: fake))

        result = CliRunner().invoke(protection.app, ["default"])

        self.assertEqual(result.exit_code, 0, result.output)
        self.assertEqual(json.loads(result.output), {"enforce": True})
        self.assertEqual(fake.calls, [("read", None)])

    def test_the_default_is_set_on_and_off(self):
        fake = Defaults()
        self.patch(client.Remote, "from_credentials", classmethod(lambda cls: fake))
        runner = CliRunner()

        on = runner.invoke(protection.app, ["default", "--enforce"])
        off = runner.invoke(
            protection.app, ["default", "--no-enforce", "--organization", "acme"]
        )

        self.assertEqual(json.loads(on.output), {"enforce": True})
        self.assertEqual(json.loads(off.output), {"enforce": False})
        self.assertEqual(fake.calls, [("set", True, None), ("set", False, "acme")])
