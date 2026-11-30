"""Whatever the API builds to preflight, preview or release a target signs identity tokens about the app, as the worker does."""

from __future__ import annotations

import importlib
import json
import unittest
from base64 import urlsafe_b64decode
from pathlib import Path
from unittest import mock

from action_platform.core.context import Context
from action_platform.testing.operations import MockTarget
from tests.test_access import GateCase

BASE = "/api/v1/projects/p1/apps/a1"
AWS = "sts.amazonaws.com"
PREFIX = "https://aws.amazon.com/tags"


def claims_of(token: str) -> dict:
    return json.loads(urlsafe_b64decode(token.split(".")[1] + "=="))


class Probe(MockTarget):
    seen: list[str | None] = []

    def preflight(self, ctx: Context) -> None:
        Probe.seen.append(ctx.identity_token(AWS))


class ApiIdentityTest(GateCase):
    def setUp(self):
        super().setUp()
        from app.repositories.configuration.config_store import ConfigStore

        Probe.seen = []
        self.registry_id = self.register()
        self.scopes("dev")
        ConfigStore(self.app.state.db).set(
            self.registry_id,
            {
                "project": {"name": "demo"},
                "deploy": {"targets": [{"name": "probe", "kind": "probe"}]},
            },
        )
        self.patch(
            "action_platform.core.module.load_deploy_targets",
            value=lambda: {"probe": Probe},
        )

    legacy = {"authorization": "Bearer shared"}

    def spy(self, module: str, name: str = "ActionPlatform") -> list:
        target = getattr(importlib.import_module(module), name)
        calls: list = []

        def build(*args, **kwargs):
            calls.append(kwargs.get("identity"))

            return target(*args, **kwargs)

        patcher = mock.patch(f"{module}.{name}", side_effect=build)
        patcher.start()
        self.addCleanup(patcher.stop)

        return calls

    def assert_signs_for_the_app(self, mint) -> None:
        self.assertIsNotNone(mint)
        claims = claims_of(mint(AWS))

        self.assertEqual(claims["app"], "demo")
        self.assertEqual(claims["project"], "web")
        self.assertEqual(claims["aud"], AWS)
        self.assertIn("action-platform:prefix", json.dumps(claims[PREFIX]))

    def test_a_deploy_dry_run_hands_the_target_a_token(self):
        res = self.client.post(
            f"/api/apps/{self.registry_id}/deploy",
            json={"stage": "dev", "version": "1.2.3", "dry_run": True},
            headers=self.legacy,
        )

        self.assertEqual(res.status_code, 200, res.text)
        self.assertEqual(len(Probe.seen), 1)
        self.assertIsNotNone(Probe.seen[0])
        self.assertEqual(claims_of(Probe.seen[0])["app"], "demo")

    def test_the_scope_strategies_are_built_with_an_identity(self):
        calls = self.spy("app.services.wiring", "DeploymentsService")

        res = self.client.get(f"{BASE}/scopes/dev/strategies", headers=self.h())

        self.assertEqual(res.status_code, 200, res.text)
        self.assert_signs_for_the_app(calls[0])

    def test_a_release_preview_is_built_with_an_identity(self):
        calls = self.spy("app.services.releases.service")

        self.client.get(
            f"/api/apps/{self.registry_id}/next-version", headers=self.legacy
        )

        self.assertEqual(len(calls), 1)
        self.assert_signs_for_the_app(calls[0])

    def test_an_app_the_platform_does_not_know_gets_no_identity(self):
        from app.services.deployments.identity import AppIdentity

        identity = AppIdentity(
            self.app.state.db, self.app.state.sealer, "https://ap.test"
        )

        self.assertIsNone(identity.of_registry("missing"))
        self.assertIsNotNone(identity.of_registry(self.registry_id, "dev"))

    def signer(self):
        from app.services.deployments.identity import AppIdentity

        return AppIdentity(
            self.app.state.db, self.app.state.sealer, "https://ap.test"
        ).of_registry(self.registry_id)

    def prefix_of(self, token: str) -> str:
        return claims_of(token)[PREFIX]["principal_tags"]["action-platform:prefix"][0]

    def test_a_deploy_is_signed_for_its_scope_with_the_readable_prefix(self):
        token = Context(Path("."), stage="dev", identity=self.signer()).identity_token(
            AWS
        )

        claims = claims_of(token)
        self.assertEqual(claims["stage"], "dev")
        self.assertEqual(self.prefix_of(token), f"ap-{claims['organization']}-demo")

    def test_a_scope_made_under_the_old_prefix_keeps_it(self):
        from app.core.db.models import AwsLegacyPrefix

        with self.app.state.db.session() as s:
            s.add(AwsLegacyPrefix(app_id="a1", stage="prod", prefix="ap-acme-web-demo"))

        signer = self.signer()
        prod = Context(Path("."), stage="prod", identity=signer).identity_token(AWS)
        dev = Context(Path("."), stage="dev", identity=signer).identity_token(AWS)

        self.assertEqual(self.prefix_of(prod), "ap-acme-web-demo")
        self.assertEqual(claims_of(prod)["stage"], "prod")
        self.assertEqual(
            self.prefix_of(dev), f"ap-{claims_of(dev)['organization']}-demo"
        )


if __name__ == "__main__":
    unittest.main()
