from __future__ import annotations

import unittest

from action_platform.core.context import DeployResult
from action_platform.testing.operations import MockTarget
from tests.test_approval_gate import ApprovalCase

try:
    from fastapi.testclient import TestClient
except ImportError:
    TestClient = None

TOKENS = "/api/v1/projects/p1/apps/a1/services/secrets/runtime-tokens"


class EnvTarget(MockTarget):
    def __init__(self) -> None:
        super().__init__()
        self.received: list[dict[str, str]] = []
        self.fail: Exception | None = None
        self.refuse = False

    def environment(self, ctx, variables):
        self.received.append(dict(variables))

    def deploy(self, ctx):
        if self.fail is not None:
            raise self.fail

        if self.refuse:
            return DeployResult(ok=False, target=self.name, version=ctx.next_version)

        return super().deploy(ctx)


@unittest.skipUnless(TestClient, "fastapi is not installed")
class DeployTokenTest(ApprovalCase):
    def setUp(self):
        super().setUp()
        self.target = EnvTarget()
        self.patch(
            "action_platform.core.module.load_deploy_targets",
            value=lambda: {"mock": lambda **_: self.target},
        )
        self.as_role("owner")

    def enable(self):
        from app.modules.services import AppServicesService

        with self.app.state.db.session() as s:
            AppServicesService(s).enable("a1", "secrets", None, None)

    def shipped(self) -> None:
        res = self.deploy("dev")
        self.assertEqual(res.status_code, 202, res.text)
        self.work()

    def tokens(self) -> list:
        from sqlalchemy import select

        from app.modules.services.models.secrets import RuntimeToken

        with self.app.state.db.session() as s:
            rows = s.scalars(select(RuntimeToken).order_by(RuntimeToken.created_at))

            return [
                (r.id, r.scope, r.issued_on_deploy, r.revoked_at is not None)
                for r in rows
            ]

    def audited(self) -> list[str]:
        from sqlalchemy import select

        from app.core.db.models import AuditEvent

        with self.app.state.db.session() as s:
            return [
                k
                for k in s.scalars(select(AuditEvent.kind))
                if k.startswith("runtime_token.")
            ]

    def manual(self) -> str:
        from app.modules.services.repositories.secrets import RuntimeTokenStore
        from app.modules.services.services.secrets.runtime.tokens import (
            digest_of,
            new_token,
        )

        token = new_token()

        with self.app.state.db.session() as s:
            row = RuntimeTokenStore(s).add(
                self.org["id"],
                "a1",
                "dev",
                "laptop",
                token[:12],
                digest_of(token),
                None,
                None,
                "",
            )

            return row.id

    def test_an_app_without_the_service_gets_no_token(self):
        self.shipped()

        self.assertEqual(self.target.deployed, ["1.2.3"])
        self.assertEqual(self.target.received, [])
        self.assertEqual(self.tokens(), [])

    def test_a_deploy_injects_a_fresh_token_and_the_api_url(self):
        from app.modules.services.models.secrets import RuntimeToken
        from app.modules.services.services.secrets.runtime.tokens import digest_of

        self.enable()
        self.shipped()

        [env] = self.target.received
        [(token_id, scope, on_deploy, revoked)] = self.tokens()

        self.assertEqual(set(env), {"AP_RUNTIME_TOKEN", "AP_API_URL"})
        self.assertTrue(env["AP_RUNTIME_TOKEN"].startswith("apsr_"))
        self.assertEqual((scope, on_deploy, revoked), ("dev", True, False))

        with self.app.state.db.session() as s:
            row = s.get(RuntimeToken, token_id)

            self.assertEqual(row.digest, digest_of(env["AP_RUNTIME_TOKEN"]))
            self.assertNotIn(env["AP_RUNTIME_TOKEN"], (row.digest, row.prefix))

        listed = self.client.get(TOKENS, headers=self.h()).text

        self.assertNotIn(env["AP_RUNTIME_TOKEN"], listed)
        self.assertEqual(self.audited(), ["runtime_token.issued_on_deploy"])

    def test_the_next_deploy_rotates_the_deploy_token_and_keeps_manual_ones(self):
        self.enable()
        manual = self.manual()
        self.shipped()
        self.clear()
        self.shipped()

        first, second = self.target.received
        rows = {r[0]: r for r in self.tokens()}
        issued = [r for r in rows.values() if r[2]]

        self.assertNotEqual(first["AP_RUNTIME_TOKEN"], second["AP_RUNTIME_TOKEN"])
        self.assertEqual(sorted(r[3] for r in issued), [False, True])
        self.assertFalse(rows[manual][3])
        self.assertEqual(
            sorted(self.audited()),
            [
                "runtime_token.issued_on_deploy",
                "runtime_token.issued_on_deploy",
                "runtime_token.rotated",
            ],
        )

    def test_a_failed_deploy_revokes_the_new_token_and_keeps_the_old_one(self):
        self.enable()
        self.shipped()
        [(old, *_)] = self.tokens()
        self.clear()
        self.target.fail = RuntimeError("target down")
        self.shipped()

        rows = {r[0]: r for r in self.tokens()}
        retried = [rows[k][3] for k in rows if k != old]

        self.assertFalse(rows[old][3])
        self.assertTrue(retried)
        self.assertTrue(all(retried))
        self.assertIn("runtime_token.discarded", self.audited())

    def test_a_deploy_the_target_reports_failed_keeps_the_old_token(self):
        self.enable()
        self.shipped()
        [(old, *_)] = self.tokens()
        self.clear()
        self.target.refuse = True
        self.shipped()

        rows = {r[0]: r for r in self.tokens()}
        [new] = [k for k in rows if k != old]

        self.assertEqual((rows[old][3], rows[new][3]), (False, True))

    def test_a_dry_run_mints_nothing(self):
        self.enable()
        res = self.deploy("dev", dry_run=True)
        self.assertEqual(res.status_code, 200, res.text)

        self.assertEqual(self.target.received, [])
        self.assertEqual(self.tokens(), [])
