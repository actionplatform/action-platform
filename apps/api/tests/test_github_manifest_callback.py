"""The manifest callback: a created GitHub App sends the page back to the install step."""

from __future__ import annotations

from unittest import mock

from action_platform.core.exception import ProviderError
from app.services.integrations.hosts import GithubProvider
from tests.test_access import GateCase

CREATED = {
    "id": 7,
    "client_id": "cid",
    "client_secret": "sec",
    "slug": "ap",
    "pem": "pem",
    "webhook_secret": "wh",
}


class ManifestCallbackTest(GateCase):
    def state(self) -> str:
        res = self.client.post(
            "/api/v1/oauth/github/manifest",
            json={
                "origin": "https://ap.example.com",
                "host": "ap",
                "return_to": "/connect/git",
            },
            headers=self.h(),
        )

        return res.json()["state"]

    def callback(self, **conversion) -> dict:
        state = self.state()

        with mock.patch.object(GithubProvider, "convert_manifest", **conversion):
            res = self.client.post(
                "/api/v1/oauth/github/manifest/callback",
                json={"code": "c", "state": state},
                headers=self.h(),
            )

        return res.json()

    def test_created_app_returns_to_the_install_step(self):
        finished = self.callback(return_value=CREATED)

        self.assertEqual(finished["return_to"], "/connect/git")
        self.assertEqual(finished["query"], {"github_app": "ap", "step": "install"})

    def test_refused_conversion_keeps_the_error_without_a_step(self):
        finished = self.callback(
            side_effect=ProviderError("GitHub app creation failed")
        )

        self.assertNotIn("step", finished["query"])
        self.assertIn("creation failed", finished["query"]["oauth_error"])
