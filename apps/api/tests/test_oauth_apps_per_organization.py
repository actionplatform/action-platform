"""Each organization keeps its own OAuth apps and GitHub App: only its owners and admins read and change them, and nothing of one reaches another."""

from __future__ import annotations

import hashlib
import hmac
import json

from tests.roles import ROLES, RoleCase
from tests.support import register_app

GITLAB = {"client_id": "acme-cid", "client_secret": "acme-sec"}
MANAGERS = ("owner", "admin")


class OAuthAppsPerOrganizationTest(RoleCase):
    def setUp(self):
        from app.core.db.models import Session

        super().setUp()
        self.register()
        self.bob = self.outsider()
        self.beta = self.client.get("/api/v1/me", headers=self.h(self.bob)).json()[
            "organization"
        ]["id"]

        with self.app.state.db.session() as s:
            s.query(Session).filter_by(token=self.session).update(
                {"active_organization_id": self.org["id"]}
            )

    def rows(self, token: str | None = None) -> dict[str, dict]:
        res = self.client.get("/api/v1/oauth/apps", headers=self.h(token))
        assert res.status_code == 200, res.text

        return {r["provider"]: r for r in res.json()}

    def save(self, body: dict, token: str | None = None) -> int:
        return self.client.put(
            "/api/v1/oauth/apps/gitlab", json=body, headers=self.h(token)
        ).status_code

    def test_only_owners_and_admins_read_and_change_their_apps(self):
        for role in ROLES:
            with self.subTest(role=role):
                self.as_role(role)
                manager = role in MANAGERS

                self.assertEqual(
                    self.client.get("/api/v1/oauth/apps", headers=self.h()).status_code,
                    200 if manager else 403,
                )
                self.assertEqual(self.save(GITLAB), 204 if manager else 403)
                self.assertEqual(
                    self.client.delete(
                        "/api/v1/oauth/apps/gitlab", headers=self.h()
                    ).status_code,
                    204 if manager else 403,
                )
                self.assertEqual(
                    self.client.post(
                        "/api/v1/oauth/apps/github/webhook", headers=self.h()
                    ).status_code,
                    400 if manager else 403,
                )

    def test_a_token_needs_the_admin_scope_and_no_narrowing(self):
        self.assertEqual(self.save(GITLAB, self.token("read write release")), 403)
        self.assertEqual(
            self.save(GITLAB, self.token("read write release admin project:p1")), 403
        )
        self.assertEqual(self.save(GITLAB, self.token("read write release admin")), 204)

    def test_an_app_saved_in_one_organization_is_not_seen_or_used_by_another(self):
        self.assertEqual(self.save(GITLAB), 204)

        self.assertTrue(self.rows()["gitlab"]["configured"])
        self.assertEqual(self.rows()["gitlab"]["client_id"], "acme-cid")
        self.assertFalse(self.rows(self.bob)["gitlab"]["configured"])
        self.assertIsNone(self.rows(self.bob)["gitlab"]["client_id"])
        started = self.client.post(
            "/api/v1/oauth/gitlab/start",
            json={"origin": "https://ap.example.com"},
            headers=self.h(self.bob),
        )
        self.assertEqual(started.status_code, 400, started.text)
        self.assertIn("not configured", started.json()["detail"])

    def test_each_organization_changes_and_clears_only_its_own(self):
        self.assertEqual(self.save(GITLAB), 204)
        self.assertEqual(
            self.save({"client_id": "beta-cid", "client_secret": "beta-sec"}, self.bob),
            204,
        )

        self.assertEqual(self.rows()["gitlab"]["client_id"], "acme-cid")
        self.assertEqual(self.rows(self.bob)["gitlab"]["client_id"], "beta-cid")

        self.client.delete("/api/v1/oauth/apps/gitlab", headers=self.h(self.bob))

        self.assertFalse(self.rows(self.bob)["gitlab"]["configured"])
        self.assertEqual(self.rows()["gitlab"]["client_id"], "acme-cid")

    def test_rotating_the_github_app_webhook_secret_stays_in_the_organization(self):
        github = {"client_id": "Iv1", "client_secret": "sec"}
        self.client.put("/api/v1/oauth/apps/github", json=github, headers=self.h())
        self.client.put(
            "/api/v1/oauth/apps/github", json=github, headers=self.h(self.bob)
        )

        self.assertEqual(
            self.client.post(
                "/api/v1/oauth/apps/github/webhook", headers=self.h()
            ).status_code,
            201,
        )

        self.assertTrue(
            self.client.get(
                "/api/v1/oauth/apps/github/webhook", headers=self.h()
            ).json()["configured"]
        )
        self.assertFalse(
            self.client.get(
                "/api/v1/oauth/apps/github/webhook", headers=self.h(self.bob)
            ).json()["configured"]
        )

    def test_a_github_app_shared_with_another_organization_rotates_for_both(self):
        from app.core.db.models import AuditEvent, OAuthApp

        with self.app.state.db.session() as s:
            for organization_id in (self.org["id"], self.beta):
                s.add(
                    OAuthApp(
                        organization_id=organization_id,
                        provider="github",
                        client_id="Iv1",
                        client_secret_encrypted=self.app.state.sealer.seal("sec"),
                        app_id="77",
                    )
                )

        info = self.client.get("/api/v1/oauth/apps/github/webhook", headers=self.h())

        self.assertTrue(info.json()["shared"])

        res = self.client.post("/api/v1/oauth/apps/github/webhook", headers=self.h())

        self.assertEqual(res.status_code, 201, res.text)
        self.assertEqual(res.json()["shared_with"], 1)
        self.assertIsNotNone(res.json()["previous_valid_until"])

        with self.app.state.db.session() as s:
            sealed = {
                row.organization_id: self.app.state.sealer.open(
                    row.webhook_secret_encrypted
                )
                for row in s.query(OAuthApp).filter_by(app_id="77")
            }
            events = {
                row.organization_id: row
                for row in s.query(AuditEvent).filter_by(kind="webhook_secret.rotated")
            }

            self.assertEqual(set(sealed.values()), {res.json()["secret"]})
            self.assertEqual(set(events), {self.org["id"], self.beta})
            self.assertIsNone(events[self.beta].actor_id)

            for event in events.values():
                self.assertNotIn(res.json()["secret"], event.payload)


class GithubAppRoutingTest(RoleCase):
    def setUp(self):
        super().setUp()
        self.register()
        self.bob = self.outsider()
        self.beta = self.client.get("/api/v1/me", headers=self.h(self.bob)).json()[
            "organization"
        ]["id"]
        self.track("p1", "a1", self.org["id"], "h1")
        self.track("p2", "a2", self.beta, "h2")

    def track(self, project: str, app: str, organization_id: str, host: str) -> None:
        from app.core.db.models import App, Project, RegistryEntry, SourceHost

        if project != "p1":
            registry_id = register_app(self.app, self.url)

            with self.app.state.db.session() as s:
                s.add(
                    Project(
                        id=project,
                        organization_id=organization_id,
                        name=project,
                        slug=project,
                    )
                )
                s.add(
                    App(id=app, project_id=project, registry_id=registry_id, name=app)
                )

        with self.app.state.db.session() as s:
            s.add(
                SourceHost(
                    id=host,
                    organization_id=organization_id,
                    kind="github",
                    name="GitHub",
                    auth_kind="token",
                    token_encrypted=self.app.state.sealer.seal("ghp"),
                )
            )
            row = s.get(App, app)
            row.source_host_id = host
            s.get(
                RegistryEntry, row.registry_id
            ).url = "https://github.com/acme/demo.git"

    def github_app(self, organization_id: str, app_id: str, secret: str) -> None:
        from app.core.db.models import OAuthApp

        with self.app.state.db.session() as s:
            s.add(
                OAuthApp(
                    organization_id=organization_id,
                    provider="github",
                    client_id=f"Iv1-{organization_id}",
                    client_secret_encrypted=self.app.state.sealer.seal("sec"),
                    slug="ap",
                    app_id=app_id,
                    webhook_secret_encrypted=self.app.state.sealer.seal(secret),
                )
            )

    def deliver(self, app_id: str, secret: str):
        body = json.dumps({"repository": {"full_name": "acme/demo"}}).encode()
        signature = hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()

        return self.client.post(
            "/api/v1/webhooks/github-app",
            content=body,
            headers={
                "x-github-event": "push",
                "x-github-hook-installation-target-id": app_id,
                "x-hub-signature-256": f"sha256={signature}",
                "content-type": "application/json",
            },
        )

    def queued_apps(self, res) -> list[str]:
        from app.core.db.models import Job

        assert res.status_code == 202, res.text

        with self.app.state.db.session() as s:
            return sorted(s.get(Job, id).app_id for id in res.json()["queued"])

    def test_a_delivery_reaches_only_the_organization_whose_app_signed_it(self):
        self.github_app(self.org["id"], "77", "acme-hook")
        self.github_app(self.beta, "88", "beta-hook")

        self.assertEqual(self.queued_apps(self.deliver("77", "acme-hook")), ["a1"])
        self.assertEqual(self.queued_apps(self.deliver("88", "beta-hook")), ["a2"])
        self.assertEqual(self.deliver("77", "beta-hook").status_code, 403)
        self.assertEqual(self.deliver("99", "acme-hook").status_code, 404)

    def test_a_shared_app_reaches_each_organization_whose_secret_matches(self):
        self.github_app(self.org["id"], "77", "acme-hook")
        self.github_app(self.beta, "77", "beta-hook")

        self.assertEqual(self.queued_apps(self.deliver("77", "acme-hook")), ["a1"])
        self.assertEqual(self.queued_apps(self.deliver("77", "beta-hook")), ["a2"])

    def rotate(self) -> str:
        res = self.client.post("/api/v1/oauth/apps/github/webhook", headers=self.h())
        assert res.status_code == 201, res.text

        return res.json()["secret"]

    def age_rotation(self, hours: int) -> None:
        from datetime import timedelta

        from app.core.db.models import OAuthApp

        with self.app.state.db.session() as s:
            for row in s.query(OAuthApp).filter_by(app_id="77"):
                row.webhook_secret_rotated_at -= timedelta(hours=hours)

    def test_rotating_a_shared_app_keeps_both_organizations_receiving(self):
        self.github_app(self.org["id"], "77", "old-hook")
        self.github_app(self.beta, "77", "old-hook")
        secret = self.rotate()

        self.assertEqual(self.queued_apps(self.deliver("77", "old-hook")), ["a1", "a2"])
        self.assertEqual(self.queued_apps(self.deliver("77", secret)), ["a1", "a2"])

    def test_the_old_secret_is_refused_once_the_overlap_ends(self):
        self.github_app(self.org["id"], "77", "old-hook")
        self.github_app(self.beta, "77", "old-hook")
        secret = self.rotate()
        self.age_rotation(25)

        self.assertEqual(self.deliver("77", "old-hook").status_code, 403)
        self.assertEqual(self.queued_apps(self.deliver("77", secret)), ["a1", "a2"])

    def test_a_second_rotation_drops_the_first_secret(self):
        self.github_app(self.org["id"], "77", "old-hook")
        self.github_app(self.beta, "77", "old-hook")
        first = self.rotate()
        second = self.rotate()

        self.assertEqual(self.deliver("77", "old-hook").status_code, 403)
        self.assertEqual(self.queued_apps(self.deliver("77", first)), ["a1", "a2"])
        self.assertEqual(self.queued_apps(self.deliver("77", second)), ["a1", "a2"])

    def test_rotating_leaves_other_apps_alone(self):
        self.github_app(self.org["id"], "77", "acme-hook")
        self.github_app(self.beta, "88", "beta-hook")
        self.rotate()

        self.assertEqual(self.queued_apps(self.deliver("88", "beta-hook")), ["a2"])

    def test_an_app_kept_without_its_id_still_takes_its_deliveries(self):
        self.github_app(self.org["id"], None, "acme-hook")

        self.assertEqual(self.queued_apps(self.deliver("77", "acme-hook")), ["a1"])


class GithubAppCrossTenantTest(GithubAppRoutingTest):
    def post(self, body: bytes, headers: dict[str, str]):
        return self.client.post(
            "/api/v1/webhooks/github-app",
            content=body,
            headers={"content-type": "application/json", **headers},
        )

    def signed(
        self, payload: dict, secret: str, event: str = "push", app_id: str = "77"
    ):
        body = json.dumps(payload).encode()
        signature = hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()

        return self.post(
            body,
            {
                "x-github-event": event,
                "x-github-hook-installation-target-id": app_id,
                "x-hub-signature-256": f"sha256={signature}",
            },
        )

    def seen(self) -> dict[str, object]:
        from app.core.db.models import App

        with self.app.state.db.session() as s:
            return {app: s.get(App, app).last_webhook_at for app in ("a1", "a2")}

    def versions(self) -> dict[str, int]:
        from app.core.db.models import OAuthApp

        with self.app.state.db.session() as s:
            return {
                row.organization_id: row.installations_version or 0
                for row in s.query(OAuthApp)
            }

    def test_a_push_updates_only_the_signing_organization_app(self):
        self.github_app(self.org["id"], "77", "acme-hook")
        self.github_app(self.beta, "77", "beta-hook")

        self.assertEqual(self.queued_apps(self.deliver("77", "acme-hook")), ["a1"])
        seen = self.seen()
        self.assertIsNotNone(seen["a1"])
        self.assertIsNone(seen["a2"])

    def test_payload_fields_never_pick_the_organization(self):
        self.github_app(self.org["id"], "77", "acme-hook")
        self.github_app(self.beta, "88", "beta-hook")
        payload = {
            "repository": {"full_name": "acme/demo", "owner": {"login": "beta"}},
            "organization": {"id": self.beta, "login": "beta"},
            "installation": {"id": 999, "account": {"login": "beta"}},
            "organization_id": self.beta,
        }

        res = self.signed(payload, "acme-hook")
        self.assertEqual(self.queued_apps(res), ["a1"])
        self.assertIsNone(self.seen()["a2"])

    def test_a_spoofed_app_id_header_cannot_reach_another_organization(self):
        self.github_app(self.org["id"], "77", "acme-hook")
        self.github_app(self.beta, "88", "beta-hook")

        res = self.signed(
            {"repository": {"full_name": "acme/demo"}}, "acme-hook", app_id="88"
        )
        self.assertEqual(res.status_code, 403)
        self.assertEqual(self.seen(), {"a1": None, "a2": None})

    def test_unknown_or_replayed_installation_ids_do_not_widen_the_routing(self):
        self.github_app(self.org["id"], "77", "acme-hook")
        self.github_app(self.beta, "77", "beta-hook")

        for installation in (1, 2, 123456789, None):
            payload = {
                "repository": {"full_name": "acme/demo"},
                "installation": {"id": installation},
            }
            self.assertEqual(
                self.queued_apps(self.signed(payload, "acme-hook")), ["a1"]
            )

        self.assertIsNone(self.seen()["a2"])

    def test_forged_deliveries_are_refused(self):
        self.github_app(self.org["id"], "77", "acme-hook")
        body = json.dumps({"repository": {"full_name": "acme/demo"}}).encode()
        good = hmac.new(b"acme-hook", body, hashlib.sha256).hexdigest()
        empty = hmac.new(b"", body, hashlib.sha256).hexdigest()
        tampered = json.dumps({"repository": {"full_name": "acme/other"}}).encode()
        cases = [
            (body, {}),
            (body, {"x-hub-signature-256": ""}),
            (body, {"x-hub-signature-256": "sha256=nope"}),
            (body, {"x-hub-signature-256": good}),
            (body, {"x-hub-signature-256": f"sha1={good}"}),
            (body, {"x-hub-signature-256": f"sha256={empty}"}),
            (tampered, {"x-hub-signature-256": f"sha256={good}"}),
        ]

        for content, extra in cases:
            headers = {
                "x-github-event": "push",
                "x-github-hook-installation-target-id": "77",
                **extra,
            }
            self.assertEqual(self.post(content, headers).status_code, 403, extra)

        self.assertEqual(self.seen(), {"a1": None, "a2": None})

    def test_an_empty_secret_never_verifies(self):
        from app.core.db.models import OAuthApp

        self.github_app(self.org["id"], "77", "acme-hook")

        with self.app.state.db.session() as s:
            row = s.query(OAuthApp).filter_by(organization_id=self.org["id"]).one()
            row.webhook_secret_encrypted = self.app.state.sealer.seal("")

        res = self.signed({"repository": {"full_name": "acme/demo"}}, "")
        self.assertEqual(res.status_code, 403)

    def test_an_installation_event_moves_only_the_signing_organization(self):
        self.github_app(self.org["id"], "77", "acme-hook")
        self.github_app(self.beta, "77", "beta-hook")
        payload = {
            "action": "created",
            "installation": {"id": 5, "account": {"login": "beta"}},
        }

        res = self.signed(payload, "acme-hook", event="installation")
        self.assertEqual(res.status_code, 202, res.text)
        self.assertEqual(self.versions(), {self.org["id"]: 1, self.beta: 0})
