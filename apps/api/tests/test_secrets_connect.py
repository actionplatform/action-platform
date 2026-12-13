from __future__ import annotations

import unittest
from unittest import mock

from action_platform.providers.secrets.aws_ssm import CONNECT_TEMPLATE, SsmBackend
from tests.secrets_support import CONNECTIONS, SecretsCase

try:
    from fastapi.testclient import TestClient
except ImportError:
    TestClient = None

MODULE = "app.modules.services.services.secrets.connections.backends"
TEMPLATE = "/api/v1/services/secrets/backends/{}/connect.yaml"


@unittest.skipUnless(TestClient, "fastapi is not installed")
class ConnectTest(SecretsCase):
    def ssm(self) -> None:
        installed = {"aws-ssm": SsmBackend, self.backend.slug: self.backend}
        self.enterContext(mock.patch(f"{MODULE}.backends", return_value=installed))
        self.enterContext(
            mock.patch(f"{MODULE}.backend_class", side_effect=installed.__getitem__)
        )

    def test_a_connection_without_a_name_takes_the_backend_name(self):
        row = self.connect(name="")

        self.assertEqual(row["name"], self.backend.name)
        self.assertTrue(row["is_default"])

    def test_the_backends_list_their_connect_form(self):
        self.ssm()
        listed = self.client.get(CONNECTIONS, headers=self.h()).json()
        found = {b["slug"]: b["options"] for b in listed["backends"]}

        self.assertEqual([o["key"] for o in found["aws-ssm"]], ["account"])
        self.assertEqual(found["aws-ssm"][0]["action_label"], "Connect AWS")
        self.assertIn("{organization}", found["aws-ssm"][0]["action_copy"])
        self.assertEqual(found[self.backend.slug], [])

    def test_the_connect_template_is_served_without_a_session(self):
        self.ssm()
        res = self.client.get(TEMPLATE.format("aws-ssm"))

        self.assertEqual(res.status_code, 200, res.text)
        self.assertEqual(res.text, CONNECT_TEMPLATE.read_text(encoding="utf-8"))

    def test_a_backend_without_a_template_answers_404(self):
        self.ssm()

        for slug in (self.backend.slug, "nope"):
            res = self.client.get(TEMPLATE.format(slug))

            self.assertEqual(res.status_code, 404, res.text)

    def test_an_ssm_connection_takes_only_the_account_id(self):
        self.ssm()
        res = self.client.post(
            CONNECTIONS,
            json={"plugin": "aws-ssm", "account": "123456789012"},
            headers=self.h(),
        )

        self.assertEqual(res.status_code, 201, res.text)
        self.assertEqual(res.json()["name"], SsmBackend.name)
        self.assertEqual(res.json()["account"], "123456789012")
        self.assertTrue(res.json()["is_default"])
