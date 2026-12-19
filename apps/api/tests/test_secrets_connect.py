from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from unittest import mock

from action_platform.abc.plugin import Option
from action_platform.testing.secrets import MemorySecretBackend
from tests.secrets_support import CONNECTIONS, SecretsCase

try:
    from fastapi.testclient import TestClient
except ImportError:
    TestClient = None

MODULE = "app.modules.services.services.secrets.connections.backends"
TEMPLATE = "/api/v1/services/secrets/backends/{}/connect.yaml"
CONNECT_TEMPLATE = Path(tempfile.mkdtemp()) / "connect.yaml"
CONNECT_TEMPLATE.write_text("Description: connect stack\n", encoding="utf-8")


class ConnectableBackend(MemorySecretBackend):
    slug = "connectable"
    name = "Connectable"
    connect_template = CONNECT_TEMPLATE
    options = (
        Option(
            key="account",
            label="Account ID",
            action_label="Connect AWS",
            action_copy="deploy --organization {organization}",
        ),
    )


@unittest.skipUnless(TestClient, "fastapi is not installed")
class ConnectTest(SecretsCase):
    def connectable(self) -> None:
        installed = {
            ConnectableBackend.slug: ConnectableBackend,
            self.backend.slug: self.backend,
        }
        self.enterContext(mock.patch(f"{MODULE}.backends", return_value=installed))
        self.enterContext(
            mock.patch(f"{MODULE}.backend_class", side_effect=installed.__getitem__)
        )

    def test_a_connection_without_a_name_takes_the_backend_name(self):
        row = self.connect(name="")

        self.assertEqual(row["name"], self.backend.name)
        self.assertTrue(row["is_default"])

    def test_the_backends_list_their_connect_form(self):
        self.connectable()
        listed = self.client.get(CONNECTIONS, headers=self.h()).json()
        found = {b["slug"]: b["options"] for b in listed["backends"]}

        self.assertEqual(
            [o["key"] for o in found[ConnectableBackend.slug]], ["account"]
        )
        self.assertEqual(
            found[ConnectableBackend.slug][0]["action_label"], "Connect AWS"
        )
        self.assertIn(
            "{organization}", found[ConnectableBackend.slug][0]["action_copy"]
        )
        self.assertEqual(found[self.backend.slug], [])

    def test_the_connect_template_is_served_without_a_session(self):
        self.connectable()
        res = self.client.get(TEMPLATE.format(ConnectableBackend.slug))

        self.assertEqual(res.status_code, 200, res.text)
        self.assertEqual(res.text, CONNECT_TEMPLATE.read_text(encoding="utf-8"))

    def test_a_backend_without_a_template_answers_404(self):
        self.connectable()

        for slug in (self.backend.slug, "nope"):
            res = self.client.get(TEMPLATE.format(slug))

            self.assertEqual(res.status_code, 404, res.text)

    def test_a_connection_takes_only_the_account_id(self):
        self.connectable()
        res = self.client.post(
            CONNECTIONS,
            json={"plugin": ConnectableBackend.slug, "account": "123456789012"},
            headers=self.h(),
        )

        self.assertEqual(res.status_code, 201, res.text)
        self.assertEqual(res.json()["name"], ConnectableBackend.name)
        self.assertEqual(res.json()["account"], "123456789012")
        self.assertTrue(res.json()["is_default"])

    def test_a_tested_connection_lists_checked_at_with_its_offset(self):
        row = self.connect()
        tested = self.client.post(f"{CONNECTIONS}/{row['id']}/test", headers=self.h())

        self.assertEqual(tested.status_code, 200, tested.text)

        listed = self.client.get(CONNECTIONS, headers=self.h()).json()
        checked = listed["items"][0]["checked_at"]

        self.assertTrue(checked.endswith(("Z", "+00:00")), checked)
