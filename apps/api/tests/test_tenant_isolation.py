from __future__ import annotations

from datetime import timedelta

from tests.test_access import GateCase

MARK = "zz-acme-only"


class TenantIsolationCase(GateCase):
    def setUp(self):
        super().setUp()
        self.registry_id = self.register()
        self.seed_acme()
        self.beta = self.second_organization()

    def seed_acme(self) -> None:
        from app.core.db.models import (
            App,
            Deployment,
            Invitation,
            Job,
            Project,
            Scope,
            SourceHost,
            Team,
            TemplateSource,
        )
        from app.modules.agents.models.sessions import AgentSession
        from app.modules.context.models import ContextEntry
        from app.modules.governance.models.freezes import Freeze
        from app.modules.services.models.secrets.connections import SecretConnection
        from app.services.auth.service import now

        org = self.org["id"]

        with self.app.state.db.session() as s:
            s.get(Project, "p1").name = MARK
            s.get(App, "a1").name = MARK
            s.add(Team(id="t-a", organization_id=org, name=MARK, slug=MARK))
            s.add(
                Invitation(
                    id="i-a",
                    organization_id=org,
                    email=f"{MARK}@example.com",
                    role="member",
                    status="pending",
                    expires_at=now() + timedelta(days=1),
                    inviter_id=self.user_id,
                )
            )
            s.add(
                SourceHost(
                    id="h-a",
                    organization_id=org,
                    kind="github",
                    name=MARK,
                    auth_kind="token",
                    token_encrypted=self.app.state.sealer.seal("tok"),
                    webhook_secret_encrypted=self.app.state.sealer.seal("hook"),
                )
            )
            s.add(
                TemplateSource(
                    id="ts-a", organization_id=org, name=MARK, url="https://x/y.git"
                )
            )
            s.add(
                Freeze(
                    id="f-a",
                    organization_id=org,
                    name=MARK,
                    starts_at=now(),
                    ends_at=now() + timedelta(days=1),
                )
            )
            s.add(
                SecretConnection(
                    id="c-a", organization_id=org, plugin="vault", name=MARK
                )
            )
            s.add(
                Scope(
                    id="scope-a", app_id="a1", name=MARK, kind="web", criticality="high"
                )
            )
            s.add(
                Job(
                    id="j-a",
                    kind="deploy",
                    organization_id=org,
                    app_id="a1",
                    payload='{"note": "' + MARK + '"}',
                )
            )
            s.add(
                Deployment(
                    id="d-a",
                    app_id="a1",
                    target=MARK,
                    kind="deploy",
                    version="1.0.0",
                    status="succeeded",
                    executor="platform",
                    external_ref="",
                )
            )
            s.add(
                ContextEntry(id="e-p", organization_id=org, project_id="p1", title=MARK)
            )
            s.add(ContextEntry(id="e-a", organization_id=org, app_id="a1", title=MARK))
            s.add(
                AgentSession(
                    id="s-a",
                    organization_id=org,
                    project_id="p1",
                    app_id="a1",
                    provider="claude",
                    title=MARK,
                    status="running",
                )
            )

    def second_organization(self) -> dict:
        from app.core.db.models import App, Invitation, Member, Project
        from app.services.auth.service import now

        with self.app.state.db.session() as s:
            s.add(
                Invitation(
                    id="i-bia",
                    organization_id=self.org["id"],
                    email="bia@example.com",
                    role="member",
                    status="pending",
                    expires_at=now() + timedelta(days=1),
                    inviter_id=self.user_id,
                )
            )

        signed = self.client.post(
            "/api/auth/sign-up",
            json={
                "name": "Bia",
                "email": "bia@example.com",
                "password": "password1",
                "invitation_id": "i-bia",
            },
        )
        assert signed.status_code == 201, signed.text
        session = signed.json()["session"]["token"]
        org = self.client.post(
            "/api/auth/organizations",
            json={"name": "Beta", "slug": "beta"},
            headers=self.h(session),
        ).json()

        with self.app.state.db.session() as s:
            s.query(Member).filter(
                Member.organization_id == self.org["id"],
                Member.user_id == signed.json()["user"]["id"],
            ).delete()
            s.add(Project(id="pb", organization_id=org["id"], name="B", slug="b"))
            s.add(App(id="ab", project_id="pb", registry_id="rb", name="b"))

        return {"session": session, "org": org}

    def as_beta(self, header: str | None = None) -> dict:
        headers = self.h(self.beta["session"])

        if header:
            headers["X-Organization"] = header

        return headers

    def assert_hidden(self, method: str, path: str, **kwargs) -> None:
        for header in (None, self.org["id"], "acme"):
            res = self.client.request(
                method, path, headers=self.as_beta(header), **kwargs
            )

            self.assertIn(res.status_code, (400, 403, 404, 405, 422), (path, res.text))
            self.assertNotIn(MARK, res.text, path)

    def test_reads_by_id_are_hidden(self):
        registry = self.registry_id
        paths = [
            "/api/v1/projects/p1",
            "/api/v1/projects/p1/apps",
            "/api/v1/projects/p1/apps/a1/view",
            "/api/v1/projects/p1/apps/a1/scopes",
            "/api/v1/projects/p1/apps/a1/deployments",
            "/api/v1/projects/p1/apps/a1/deployments/d-a/steps",
            "/api/v1/projects/p1/apps/a1/deployments/d-a/events",
            "/api/v1/projects/p1/apps/a1/ci",
            "/api/v1/projects/p1/apps/a1/ci/runs",
            "/api/v1/projects/p1/apps/a1/releases",
            "/api/v1/projects/p1/apps/a1/activity",
            "/api/v1/projects/p1/apps/a1/protection",
            "/api/v1/projects/p1/apps/a1/deploy-targets",
            "/api/v1/projects/p1/apps/a1/change-runs",
            "/api/v1/projects/p1/apps/a1/services",
            "/api/v1/projects/p1/apps/a1/services/secrets",
            "/api/v1/projects/p1/apps/a1/services/secrets/runtime-tokens",
            "/api/v1/projects/p1/apps/a1/context",
            "/api/v1/projects/p1/apps/a1/context/e-a",
            "/api/v1/projects/p1/context",
            "/api/v1/projects/p1/context/e-p",
            "/api/v1/projects/p1/apps/a1/agent-sessions",
            "/api/v1/projects/p1/apps/a1/agent-sessions/s-a",
            "/api/v1/projects/p1/apps/a1/agent-sessions/s-a/events",
            "/api/v1/projects/p1/security",
            "/api/v1/projects/p1/security/apps",
            "/api/v1/projects/p1/adoption",
            f"/api/v1/apps/{registry}",
            f"/api/v1/apps/{registry}/manifest",
            f"/api/v1/apps/{registry}/commits",
            f"/api/v1/apps/{registry}/branches",
            "/api/v1/jobs/j-a",
            "/api/v1/jobs/j-a/logs",
            f"/api/v1/jobs?app={registry}",
        ]

        for path in paths:
            with self.subTest(path=path):
                self.assert_hidden("GET", path)

    def test_child_under_a_foreign_parent_is_hidden(self):
        paths = [
            "/api/v1/projects/pb/apps/a1/view",
            "/api/v1/projects/pb/apps/a1/scopes",
            "/api/v1/projects/pb/apps/a1/deployments",
            "/api/v1/projects/pb/apps/a1/context",
            "/api/v1/projects/pb/apps/a1/context/e-a",
            "/api/v1/projects/pb/apps/a1/agent-sessions/s-a",
            "/api/v1/projects/pb/apps/a1/services/secrets",
            "/api/v1/projects/pb/apps/ab/context/e-a",
            "/api/v1/projects/pb/apps/ab/agent-sessions/s-a",
            "/api/v1/projects/pb/apps/ab/deployments/d-a/steps",
            "/api/v1/projects/pb/context/e-p",
        ]

        for path in paths:
            with self.subTest(path=path):
                self.assert_hidden("GET", path)

    def test_changes_by_id_do_not_reach_another_organization(self):
        calls = [
            ("PATCH", "/api/v1/freezes/f-a", {"name": "x"}),
            ("DELETE", "/api/v1/freezes/f-a", None),
            ("PUT", "/api/v1/teams/t-a", {"name": "x"}),
            ("DELETE", "/api/v1/teams/t-a", None),
            ("PATCH", f"/api/v1/members/{self.user_id}", {"role": "member"}),
            ("DELETE", f"/api/v1/members/{self.user_id}", None),
            ("PATCH", "/api/v1/services/secrets/connections/c-a", {"name": "x"}),
            ("POST", "/api/v1/services/secrets/connections/c-a/default", None),
            ("DELETE", "/api/v1/services/secrets/connections/c-a", None),
            ("PUT", "/api/v1/projects/p1/archived", {"archived": True}),
            ("DELETE", "/api/v1/projects/p1/apps/a1/context/e-a", None),
            ("DELETE", "/api/v1/projects/pb/apps/ab/context/e-a", None),
            ("POST", "/api/v1/projects/p1/apps/a1/agent-sessions/s-a/close", {}),
            ("POST", "/api/v1/apps/a1/move", {"project": "pb"}),
        ]

        for method, path, body in calls:
            with self.subTest(path=path, method=method):
                self.assert_hidden(method, path, json=body)

        for method, path, body in (
            ("DELETE", "/api/v1/invitations/i-a", None),
            ("DELETE", "/api/v1/template-sources/ts-a", None),
            ("DELETE", "/api/v1/hosts/h-a", None),
            ("PUT", "/api/v1/hosts/h-a/token", {"token": "x"}),
            ("PUT", "/api/v1/hosts/h-a/owner", {"owner": "x"}),
            ("GET", "/api/v1/hosts/h-a/access", None),
            ("GET", "/api/v1/hosts/h-a/webhook", None),
            ("POST", "/api/v1/hosts/h-a/webhook", None),
        ):
            res = self.client.request(method, path, headers=self.as_beta(), json=body)

            self.assertNotIn(MARK, res.text, path)
            self.assertNotIn("github", res.text, path)
            self.assertNotIn('"configured":true', res.text, path)

        self.assert_acme_intact()

    def assert_acme_intact(self) -> None:
        from app.core.db.models import (
            App,
            Invitation,
            Member,
            Project,
            SourceHost,
            Team,
            TemplateSource,
        )
        from app.modules.agents.models.sessions import AgentSession
        from app.modules.context.models import ContextEntry
        from app.modules.governance.models.freezes import Freeze
        from app.modules.services.models.secrets.connections import SecretConnection

        with self.app.state.db.session() as s:
            self.assertEqual(s.get(Freeze, "f-a").name, MARK)
            self.assertEqual(s.get(Team, "t-a").name, MARK)
            self.assertEqual(s.get(Invitation, "i-a").status, "pending")
            self.assertIsNotNone(s.get(TemplateSource, "ts-a"))
            host = s.get(SourceHost, "h-a")

            self.assertEqual(self.app.state.sealer.open(host.token_encrypted), "tok")
            self.assertIsNone(host.default_owner)
            self.assertEqual(
                self.app.state.sealer.open(host.webhook_secret_encrypted), "hook"
            )
            self.assertEqual(s.get(SecretConnection, "c-a").name, MARK)
            self.assertFalse(s.get(SecretConnection, "c-a").is_default)
            self.assertIsNone(s.get(Project, "p1").archived_at)
            self.assertEqual(s.get(App, "a1").project_id, "p1")
            self.assertIsNotNone(s.get(ContextEntry, "e-a"))
            self.assertEqual(s.get(AgentSession, "s-a").status, "running")
            self.assertEqual(
                s.query(Member)
                .filter_by(organization_id=self.org["id"], user_id=self.user_id)
                .one()
                .role,
                "owner",
            )

    def test_lists_and_aggregates_show_only_the_own_organization(self):
        paths = [
            "/api/v1/projects",
            "/api/v1/apps",
            "/api/v1/teams",
            "/api/v1/members",
            "/api/v1/invitations",
            "/api/v1/template-sources",
            "/api/v1/hosts",
            "/api/v1/ci-hosts",
            "/api/v1/freezes",
            "/api/v1/calendar",
            "/api/v1/approvals",
            "/api/v1/approvals/counts",
            "/api/v1/audit-events",
            "/api/v1/services/secrets/connections",
            "/api/v1/events/stream?follow=false",
            "/api/v1/me",
            "/api/v1/organizations",
        ]

        for path in paths:
            for header in (None, self.org["id"], "acme"):
                with self.subTest(path=path, header=header):
                    res = self.client.get(path, headers=self.as_beta(header))

                    self.assertNotIn(MARK, res.text, path)
                    self.assertNotIn(self.registry_id, res.text, path)

    def test_the_owner_still_sees_their_rows(self):
        res = self.client.get(
            "/api/v1/projects/p1/apps/a1/context/e-a", headers=self.h()
        )

        self.assertEqual(res.status_code, 200, res.text)
        self.assertIn(MARK, res.text)
        self.assertEqual(
            self.client.get("/api/v1/jobs/j-a", headers=self.h()).status_code, 200
        )

        for path in ("/api/v1/teams", "/api/v1/freezes", "/api/v1/invitations"):
            self.assertIn(MARK, self.client.get(path, headers=self.h()).text, path)
