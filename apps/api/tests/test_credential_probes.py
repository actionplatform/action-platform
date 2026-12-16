"""Testing a CI server and probing a code host use the organization's stored credentials: only `connect.manage` (an owner) tests a CI server and `org.manage` probes a code host, with an admin-scope token."""

from __future__ import annotations

import unittest
from unittest import mock

from tests.support import ServerRunner, seat_everywhere
from tests.test_access import GateCase

try:
    from fastapi.testclient import TestClient
except ImportError:
    TestClient = None

ROLES = {
    "owner": 200,
    "admin": 200,
    "maintainer": 403,
    "deployer": 403,
    "developer": 403,
    "viewer": 403,
    "teamless": 403,
}
CONNECTORS = {**ROLES, "admin": 403}


@unittest.skipUnless(TestClient, "fastapi is not installed")
class CredentialProbesTest(GateCase):
    def setUp(self):
        super().setUp()
        self.register()
        res = self.client.post(
            "/api/v1/ci-hosts",
            json={
                "kind": "jenkins",
                "base_url": "https://ci.acme.io/",
                "token": "tok",
                "username": "ada",
            },
            headers=self.h(),
        )
        assert res.status_code == 201, res.text
        self.ci_host = res.json()["id"]
        self.probed: list[str] = []
        self.source_host()

    def source_host(self) -> None:
        from app.api.dependencies import get_host_providers
        from app.core.abc import AccessReport
        from app.core.auth.crypto import Sealer
        from app.core.db.models import SourceHost
        from app.services.integrations.hosts import GitlabProvider, HostProviders

        probed = self.probed

        class FakeGitlab(GitlabProvider):
            def access(self, creds, app_slug):
                probed.append(creds.token)
                return AccessReport(kind=self.kind, login="ana")

        self.app.dependency_overrides[get_host_providers] = lambda: HostProviders(
            FakeGitlab()
        )
        self.addCleanup(self.app.dependency_overrides.clear)

        with self.app.state.db.session() as s:
            s.add(
                SourceHost(
                    id="h1",
                    organization_id=self.org["id"],
                    kind="gitlab",
                    name="GitLab",
                    auth_kind="token",
                    token_encrypted=Sealer(self.app.state.secrets).seal("glpat"),
                )
            )

    def seat(self, role: str) -> None:
        from app.core.db.models import TeamMember

        with self.app.state.db.session() as s:
            if role == "teamless":
                seat_everywhere(s, "member")
                s.query(TeamMember).delete()
            else:
                seat_everywhere(s, role)

    def ci_check(self, headers: dict | None = None) -> tuple[int, int]:
        with mock.patch.object(ServerRunner, "test") as call:
            res = self.client.post(
                f"/api/v1/ci-hosts/{self.ci_host}/test", headers=headers or self.h()
            )

        return res.status_code, call.call_count

    def host_access(self, headers: dict | None = None) -> tuple[int, int]:
        before = len(self.probed)
        res = self.client.get("/api/v1/hosts/h1/access", headers=headers or self.h())

        return res.status_code, len(self.probed) - before

    def test_only_owners_test_a_ci_server(self):
        for role, status in CONNECTORS.items():
            with self.subTest(role=role):
                self.seat(role)
                self.assertEqual(self.ci_check(), (status, 1 if status == 200 else 0))

    def test_only_owners_and_admins_probe_a_code_host(self):
        for role, status in ROLES.items():
            with self.subTest(role=role):
                self.seat(role)
                self.assertEqual(
                    self.host_access(), (status, 1 if status == 200 else 0)
                )

    def test_a_token_without_the_admin_scope_triggers_no_call(self):
        for scope in ("read", "read write", "read write release"):
            with self.subTest(scope=scope):
                headers = self.h(self.token(scope))

                self.assertEqual(self.ci_check(headers), (403, 0))
                self.assertEqual(self.host_access(headers), (403, 0))

        admin = self.h(self.token("read write release admin"))
        self.assertEqual(self.ci_check(admin), (200, 1))
        self.assertEqual(self.host_access(admin), (200, 1))
