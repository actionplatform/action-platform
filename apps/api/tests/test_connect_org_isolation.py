from __future__ import annotations

from datetime import timedelta
from unittest import mock

from action_platform.abc import ConnectionCheck, Option, Plugin
from action_platform.plugins import registry
from tests.test_access import GateCase

NAME = "shared-name"
URL = "https://git.example.com/shared/repo.git"
SECRET_A = "secret-of-acme"
HOOK_A = "hook-of-acme"
GONE = (400, 403, 404, 405, 422)


class Vault(Plugin):
    slug = "vault"
    name = "Vault"
    options = [Option("region", "Region")]

    def register(self, surface):
        pass

    def check_connection(self, options, identity=None):
        return ConnectionCheck("connected", f"region {options.get('region')}")


class ConnectIsolationCase(GateCase):
    def setUp(self):
        super().setUp()
        registry.reset()
        self.addCleanup(registry.reset)
        found = [registry.Loaded(Vault(), "apx-vault", "0.1.0")]
        patcher = mock.patch.object(
            registry.Plugins, "find", staticmethod(lambda known=None: found)
        )
        patcher.start()
        self.addCleanup(patcher.stop)
        self.registry_id = self.register()
        self.beta = self.second_organization()
        self.seed(self.org["id"], "a")
        self.seed(self.beta["org"]["id"], "b")

    def second_organization(self) -> dict:
        from app.core.db.models import Invitation, Member
        from app.services.auth.service import now

        with self.app.state.db.session() as s:
            s.add(
                Invitation(
                    id="i-bia",
                    organization_id=self.org["id"],
                    email="bia@example.com",
                    role="viewer",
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

        return {"session": session, "org": org}

    def seal(self, value: str) -> str:
        return self.app.state.sealer.seal(value)

    def seed(self, org: str, tag: str) -> None:
        from app.core.db.models import (
            CiHost,
            OAuthApp,
            PluginCheck,
            PluginOption,
            ServiceConnection,
            SourceHost,
            TemplateSource,
        )
        from app.modules.services.models.secrets.connections import SecretConnection

        secret = SECRET_A if tag == "a" else "secret-of-beta"
        hook = HOOK_A if tag == "a" else "hook-of-beta"

        with self.app.state.db.session() as s:
            s.add(
                SourceHost(
                    id=f"h-{tag}",
                    organization_id=org,
                    kind="github",
                    name=NAME,
                    auth_kind="token",
                    token_encrypted=self.seal(secret),
                    webhook_secret_encrypted=self.seal(hook),
                )
            )
            s.add(
                SourceHost(
                    id=f"ho-{tag}",
                    organization_id=org,
                    kind="gitlab",
                    name=NAME,
                    auth_kind="oauth",
                    login=f"user-{tag}",
                    token_encrypted=self.seal(secret),
                    refresh_token_encrypted=self.seal(secret),
                )
            )
            s.add(
                CiHost(
                    id=f"ci-{tag}",
                    organization_id=org,
                    kind="jenkins",
                    name=NAME,
                    base_url=URL,
                    token_encrypted=self.seal(secret),
                )
            )
            s.add(
                SecretConnection(
                    id=f"c-{tag}", organization_id=org, plugin="vault", name=NAME
                )
            )
            s.add(
                ServiceConnection(
                    id=f"sc-{tag}",
                    organization_id=org,
                    kind="sentry",
                    login=f"login-{tag}",
                    token_encrypted=self.seal(secret),
                )
            )
            s.add(
                OAuthApp(
                    organization_id=org,
                    provider="github",
                    client_id=f"client-{tag}",
                    client_secret_encrypted=self.seal(secret),
                    webhook_secret_encrypted=self.seal(hook),
                )
            )
            s.add(
                PluginOption(
                    organization_id=org,
                    plugin="vault",
                    key="region",
                    value=f'"region-{tag}"',
                )
            )
            s.add(
                PluginCheck(
                    organization_id=org,
                    plugin="vault",
                    status="ok",
                    detail=f"detail-{tag}",
                )
            )
            s.add(
                TemplateSource(
                    id=f"ts-{tag}", organization_id=org, name=NAME, url=URL, ref="main"
                )
            )

    def hb(self) -> dict:
        return self.h(self.beta["session"])

    def b(self, method: str, path: str, **kwargs):
        return self.client.request(method, path, headers=self.hb(), **kwargs)

    def a(self, method: str, path: str, **kwargs):
        return self.client.request(method, path, headers=self.h(), **kwargs)

    def ids(self, res) -> set[str]:
        body = res.json()
        rows = body["items"] if isinstance(body, dict) and "items" in body else body

        return {r["id"] for r in rows if "id" in r}


class ListTest(ConnectIsolationCase):
    def test_hosts_list_shows_only_the_callers_rows(self):
        for owner, mine, theirs in (
            (self.a, {"h-a", "ho-a"}, {"h-b", "ho-b"}),
            (self.b, {"h-b", "ho-b"}, {"h-a", "ho-a"}),
        ):
            res = owner("GET", "/api/v1/hosts")

            self.assertEqual(res.status_code, 200, res.text)
            self.assertEqual(self.ids(res), mine)
            self.assertFalse(self.ids(res) & theirs)

    def test_ci_hosts_list_shows_only_the_callers_rows(self):
        self.assertEqual(self.ids(self.a("GET", "/api/v1/ci-hosts")), {"ci-a"})
        self.assertEqual(self.ids(self.b("GET", "/api/v1/ci-hosts")), {"ci-b"})

    def test_paged_lists_show_only_the_callers_rows(self):
        paged = self.b("GET", "/api/v1/hosts?page=1&per=50")

        self.assertEqual(paged.status_code, 200, paged.text)
        self.assertEqual(self.ids(paged), {"h-b", "ho-b"})
        self.assertNotIn("h-a", paged.text)

    def test_ci_activity_shows_only_the_callers_hosts(self):
        mine = self.b("GET", "/api/v1/ci-hosts/activity")

        self.assertEqual(mine.status_code, 200, mine.text)
        self.assertNotIn("ci-a", mine.text)

        theirs = self.a("GET", "/api/v1/ci-hosts/activity")

        self.assertEqual(theirs.status_code, 200, theirs.text)
        self.assertNotIn("ci-b", theirs.text)

    def test_secret_connections_list_shows_only_the_callers_rows(self):
        path = "/api/v1/services/secrets/connections"

        self.assertEqual(self.ids(self.a("GET", path)), {"c-a"})
        self.assertEqual(self.ids(self.b("GET", path)), {"c-b"})

    def test_template_sources_list_shows_only_the_callers_rows(self):
        self.assertEqual(self.ids(self.a("GET", "/api/v1/template-sources")), {"ts-a"})
        self.assertEqual(self.ids(self.b("GET", "/api/v1/template-sources")), {"ts-b"})

    def test_service_connections_show_the_callers_login(self):
        mine = self.b("GET", "/api/v1/connections")

        self.assertEqual(mine.status_code, 200, mine.text)
        self.assertIn("login-b", mine.text)
        self.assertNotIn("login-a", mine.text)

    def test_oauth_apps_show_the_callers_client(self):
        mine = self.b("GET", "/api/v1/oauth/apps")

        self.assertEqual(mine.status_code, 200, mine.text)
        self.assertIn("client-b", mine.text)
        self.assertNotIn("client-a", mine.text)

    def test_plugin_options_show_the_callers_values(self):
        mine = self.b("GET", "/api/v1/plugins/vault/options")

        self.assertEqual(mine.status_code, 200, mine.text)
        self.assertIn("region-b", mine.text)
        self.assertNotIn("region-a", mine.text)

    def test_plugin_checks_show_the_callers_answer(self):
        mine = self.b("GET", "/api/v1/connections/deploy")

        self.assertEqual(mine.status_code, 200, mine.text)
        self.assertIn("detail-b", mine.text)
        self.assertNotIn("detail-a", mine.text)

        one = self.b("GET", "/api/v1/connections/deploy/vault/check")

        self.assertEqual(one.status_code, 200, one.text)
        self.assertNotIn("detail-a", one.text)


class CrossOrganizationTest(ConnectIsolationCase):
    def test_another_organizations_rows_are_unreachable_by_id(self):
        calls = [
            ("DELETE", "/api/v1/hosts/h-a", None),
            ("DELETE", "/api/v1/hosts/ho-a", None),
            ("PUT", "/api/v1/hosts/h-a/token", {"token": "stolen"}),
            ("PUT", "/api/v1/hosts/ho-a/token", {"token": "stolen"}),
            ("PUT", "/api/v1/hosts/h-a/owner", {"owner": "stolen"}),
            ("GET", "/api/v1/hosts/h-a/access", None),
            ("GET", "/api/v1/hosts/ho-a/access", None),
            ("GET", "/api/v1/hosts/h-a/webhook", None),
            ("POST", "/api/v1/hosts/h-a/webhook", None),
            ("DELETE", "/api/v1/ci-hosts/ci-a", None),
            ("POST", "/api/v1/ci-hosts/ci-a/test", None),
            ("PATCH", "/api/v1/services/secrets/connections/c-a", {"name": "x"}),
            ("POST", "/api/v1/services/secrets/connections/c-a/default", None),
            ("POST", "/api/v1/services/secrets/connections/c-a/test", None),
            ("DELETE", "/api/v1/services/secrets/connections/c-a", None),
            ("DELETE", "/api/v1/template-sources/ts-a", None),
        ]

        for method, path, body in calls:
            with self.subTest(method=method, path=path):
                res = self.b(method, path, json=body)

                self.assertNotIn(SECRET_A, res.text)
                self.assertNotIn(HOOK_A, res.text)

        self.assert_acme_intact()

    def test_testing_a_foreign_ci_host_reports_it_missing(self):
        res = self.b("POST", "/api/v1/ci-hosts/ci-a/test")

        self.assertNotEqual(res.json(), {"ok": True, "error": None})
        self.assertFalse(res.json()["ok"])

    def test_foreign_webhook_secret_is_never_revealed_or_rotated(self):
        shown = self.b("GET", "/api/v1/hosts/h-a/webhook")

        self.assertFalse(shown.status_code == 200 and shown.json()["configured"])

        rotated = self.b("POST", "/api/v1/hosts/h-a/webhook")

        self.assertNotIn("secret", rotated.json() if rotated.status_code < 300 else {})

        from app.core.db.models import SourceHost

        with self.app.state.db.session() as s:
            host = s.get(SourceHost, "h-a")

            self.assertEqual(
                self.app.state.sealer.open(host.webhook_secret_encrypted), HOOK_A
            )

    def test_removing_own_rows_leaves_the_other_organization_alone(self):
        self.assertEqual(self.b("DELETE", "/api/v1/hosts/h-b").status_code, 204)
        self.assertEqual(self.b("DELETE", "/api/v1/ci-hosts/ci-b").status_code, 204)
        self.assertEqual(
            self.b("DELETE", "/api/v1/template-sources/ts-b").status_code, 204
        )
        self.assertEqual(
            self.b("DELETE", "/api/v1/connections/sentry").status_code, 204
        )
        self.assertEqual(self.b("DELETE", "/api/v1/oauth/apps/github").status_code, 204)

        self.assert_acme_intact()

    def test_disconnecting_a_service_never_reaches_the_other_organization(self):
        self.b("DELETE", "/api/v1/connections/sentry")

        self.assertIn("login-a", self.a("GET", "/api/v1/connections").text)

    def test_saving_plugin_options_never_reaches_the_other_organization(self):
        res = self.b(
            "PUT", "/api/v1/plugins/vault/options", json={"options": {"region": "x"}}
        )

        self.assertEqual(res.status_code, 200, res.text)
        self.assertIn("region-a", self.a("GET", "/api/v1/plugins/vault/options").text)

    def test_running_a_plugin_check_never_touches_the_other_answer(self):
        self.b("POST", "/api/v1/connections/deploy/vault/check")

        self.assertIn("detail-a", self.a("GET", "/api/v1/connections/deploy").text)

    def test_oauth_app_changes_never_reach_the_other_organization(self):
        self.b(
            "PUT",
            "/api/v1/oauth/apps/github",
            json={"client_id": "client-new", "client_secret": "new"},
        )

        mine = self.a("GET", "/api/v1/oauth/apps")

        self.assertIn("client-a", mine.text)
        self.assertNotIn("client-new", mine.text)

    def test_same_names_and_urls_do_not_collide_in_lookups(self):
        for path in ("/api/v1/hosts", "/api/v1/ci-hosts", "/api/v1/template-sources"):
            with self.subTest(path=path):
                a = self.ids(self.a("GET", path))
                b = self.ids(self.b("GET", path))

                self.assertTrue(a)
                self.assertTrue(b)
                self.assertFalse(a & b)

    def assert_acme_intact(self) -> None:
        from app.core.db.models import (
            CiHost,
            OAuthApp,
            ServiceConnection,
            SourceHost,
            TemplateSource,
        )
        from app.modules.services.models.secrets.connections import SecretConnection

        org = self.org["id"]
        sealer = self.app.state.sealer

        with self.app.state.db.session() as s:
            for host_id in ("h-a", "ho-a"):
                host = s.get(SourceHost, host_id)

                self.assertEqual(sealer.open(host.token_encrypted), SECRET_A)
                self.assertIsNone(host.default_owner)

            self.assertEqual(
                sealer.open(s.get(SourceHost, "h-a").webhook_secret_encrypted), HOOK_A
            )
            self.assertEqual(
                sealer.open(s.get(CiHost, "ci-a").token_encrypted), SECRET_A
            )
            self.assertEqual(s.get(SecretConnection, "c-a").name, NAME)
            self.assertFalse(s.get(SecretConnection, "c-a").is_default)
            self.assertIsNotNone(s.get(TemplateSource, "ts-a"))
            self.assertEqual(s.get(ServiceConnection, "sc-a").organization_id, org)
            self.assertEqual(s.get(OAuthApp, (org, "github")).client_id, "client-a")


class LinkTest(ConnectIsolationCase):
    def setUp(self):
        super().setUp()
        from app.core.db.models import App, Project

        with self.app.state.db.session() as s:
            s.add(
                Project(
                    id="pb", organization_id=self.beta["org"]["id"], name="B", slug="b"
                )
            )
            s.add(App(id="ab", project_id="pb", registry_id="rb", name="b"))

    def linked(self) -> tuple[str | None, str | None]:
        from app.core.db.models import App

        with self.app.state.db.session() as s:
            app = s.get(App, "ab")

            return app.source_host_id, getattr(app, "ci_host_id", None)

    def test_an_app_cannot_be_linked_to_a_foreign_host(self):
        for host_id in ("h-a", "ho-a"):
            with self.subTest(host=host_id):
                res = self.b(
                    "PUT",
                    "/api/v1/projects/pb/apps/ab/host",
                    json={"source_host_id": host_id},
                )

                self.assertIn(res.status_code, GONE, res.text)
                self.assertEqual(self.linked()[0], None)

    def test_an_app_cannot_be_linked_to_a_foreign_ci_host(self):
        res = self.b(
            "PUT",
            "/api/v1/projects/pb/apps/ab/ci",
            json={"ci_host_id": "ci-a", "job": "build"},
        )

        self.assertIn(res.status_code, GONE, res.text)
        self.assertEqual(self.linked()[1], None)

    def test_an_app_can_be_linked_to_its_own_hosts(self):
        host = self.b(
            "PUT", "/api/v1/projects/pb/apps/ab/host", json={"source_host_id": "h-b"}
        )

        self.assertEqual(host.status_code, 200, host.text)
        self.assertEqual(self.linked()[0], "h-b")

    def test_an_app_of_another_organization_cannot_be_linked_at_all(self):
        res = self.b(
            "PUT", "/api/v1/projects/p1/apps/a1/host", json={"source_host_id": "h-b"}
        )

        self.assertIn(res.status_code, GONE, res.text)

        from app.core.db.models import App

        with self.app.state.db.session() as s:
            self.assertIsNone(s.get(App, "a1").source_host_id)


class WebhookTest(ConnectIsolationCase):
    def setUp(self):
        super().setUp()
        from app.core.db.models import App, Project, RegistryEntry
        from app.core.shared.urls import GitUrl

        self.repo_name = GitUrl(self.url).repo

        with self.app.state.db.session() as s:
            s.add(RegistryEntry(id="rb", name="b", url=self.url))
            s.add(
                Project(
                    id="pb", organization_id=self.beta["org"]["id"], name="B", slug="b"
                )
            )
            s.add(
                App(
                    id="ab",
                    project_id="pb",
                    registry_id="rb",
                    name="b",
                    source_host_id="h-b",
                )
            )
            s.get(App, "a1").source_host_id = "h-a"

    def deliver(self, host_id: str, secret: str):
        import hashlib
        import hmac
        import json

        body = json.dumps({"repository": {"full_name": self.repo_name}}).encode()
        signature = (
            "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
        )

        return self.client.post(
            f"/api/v1/webhooks/{host_id}",
            content=body,
            headers={"x-github-event": "push", "x-hub-signature-256": signature},
        )

    def queued_apps(self) -> set[str]:
        from app.core.db.models import Job

        with self.app.state.db.session() as s:
            return {j.app_id for j in s.query(Job).filter(Job.kind == "sync").all()}

    def test_a_delivery_for_a_host_queues_only_its_organizations_apps(self):
        res = self.deliver("h-a", HOOK_A)

        self.assertEqual(res.status_code, 202, res.text)
        self.assertEqual(self.queued_apps(), {"a1"})

    def test_a_delivery_for_the_other_host_queues_only_its_apps(self):
        res = self.deliver("h-b", "hook-of-beta")

        self.assertEqual(res.status_code, 202, res.text)
        self.assertEqual(self.queued_apps(), {"ab"})

    def test_a_host_secret_never_verifies_another_hosts_delivery(self):
        for host_id, secret in (("h-a", "hook-of-beta"), ("h-b", HOOK_A)):
            with self.subTest(host=host_id):
                res = self.deliver(host_id, secret)

                self.assertEqual(res.status_code, 403, res.text)

        self.assertEqual(self.queued_apps(), set())
