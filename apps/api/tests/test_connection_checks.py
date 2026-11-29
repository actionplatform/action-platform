"""`/api/v1/connections/deploy`: whether a plugin's options really work for this organization, run with its own identity."""

from __future__ import annotations

import base64
import json
from unittest import mock

from action_platform.abc import ConnectionCheck, Option, Plugin
from action_platform.plugins import registry
from app.services.jobs.kinds import Kind
from tests.support import seat_everywhere
from tests.test_access import GateCase


def claims(token: str) -> dict:
    body = token.split(".")[1]

    return json.loads(base64.urlsafe_b64decode(body + "=" * (-len(body) % 4)))


class Vault(Plugin):
    slug = "vault"
    name = "Vault"
    options = [
        Option("url", "URL", "url", required=True),
        Option("api_key", "API key", "secret", required=True),
    ]
    seen: list = []

    def register(self, surface):
        pass

    def check_connection(self, options, identity=None):
        if not options.get("url"):
            return ConnectionCheck("not_configured", "set the url")

        token = identity("sts.amazonaws.com") if identity else ""
        Vault.seen.append((options.get("api_key"), claims(token) if token else {}))

        if options.get("api_key") == "bad":
            return ConnectionCheck("unauthorized", "401", {"url": options.get("url")})

        if options.get("api_key") == "denied":
            return ConnectionCheck(
                "unauthorized",
                "aws sts failed: An error occurred (AccessDenied) when calling the AssumeRoleWithWebIdentity operation: Not authorized to perform sts:AssumeRoleWithWebIdentity",
                {
                    "role": "arn:aws:iam::123456789012:role/action-platform/ActionPlatformDeploy",
                    "subject": "org:acme:project:web:app:demo",
                },
            )

        if options.get("api_key") == "boom":
            raise RuntimeError("down")

        return ConnectionCheck("connected", "ok", {"projects": "3"})


class Plain(Plugin):
    slug = "plain"
    options = [Option("url", "URL")]

    def register(self, surface):
        pass


class ConnectionChecksTest(GateCase):
    def setUp(self):
        super().setUp()
        Vault.seen = []
        registry.reset()
        self.addCleanup(registry.reset)
        found = [
            registry.Loaded(Vault(), "apx-vault", "0.1.0"),
            registry.Loaded(Plain(), "apx-plain", "0.1.0"),
        ]
        patcher = mock.patch.object(
            registry.Plugins, "find", staticmethod(lambda known=None: found)
        )
        patcher.start()
        self.addCleanup(patcher.stop)

    def save(self, **options):
        return self.client.put(
            "/api/v1/plugins/vault/options",
            json={"options": options},
            headers=self.h(),
        )

    def check(self, slug="vault"):
        return self.client.post(
            f"/api/v1/connections/deploy/{slug}/check", headers=self.h()
        )

    def test_an_aws_refusal_to_assume_the_role_says_what_to_change(self):
        self.save(url="https://v.test", api_key="denied")

        body = self.check().json()

        self.assertEqual(body["status"], "unauthorized")
        self.assertIn("org:acme:… is not trusted by", body["detail"])
        self.assertIn("ActionPlatformDeploy", body["detail"])
        self.assertIn("add acme to the connect stack's Organizations", body["detail"])
        self.assertIn("/connect/cloud", body["detail"])
        self.assertNotIn("AccessDenied", body["detail"])
        self.assertEqual(
            self.client.get(
                "/api/v1/connections/deploy/vault/check", headers=self.h()
            ).json()["detail"],
            body["detail"],
        )

    def test_nothing_is_known_before_a_check(self):
        got = self.client.get(
            "/api/v1/connections/deploy/vault/check", headers=self.h()
        )

        self.assertEqual(got.status_code, 200)
        self.assertIsNone(got.json()["status"])
        self.assertEqual(
            self.client.get("/api/v1/connections/deploy", headers=self.h()).json(), []
        )

    def test_the_check_runs_with_the_organizations_options_and_identity(self):
        self.save(url="https://v.test", api_key="tok")

        got = self.check()

        self.assertEqual(got.status_code, 200, got.text)
        body = got.json()
        self.assertEqual(body["status"], "connected")
        self.assertEqual(body["detail"], "ok")
        self.assertEqual(body["facts"], {"projects": "3"})
        self.assertTrue(body["checked_at"])
        key, claim = Vault.seen[0]
        self.assertEqual(key, "tok")
        self.assertEqual(claim["organization"], "acme")
        self.assertTrue(claim["sub"].startswith("org:acme:"))
        self.assertEqual(claim["aud"], "sts.amazonaws.com")

    def test_the_last_result_is_kept_and_listed(self):
        self.save(url="https://v.test", api_key="bad")
        self.check()

        last = self.client.get(
            "/api/v1/connections/deploy/vault/check", headers=self.h()
        ).json()
        every = self.client.get("/api/v1/connections/deploy", headers=self.h()).json()

        self.assertEqual(last["status"], "unauthorized")
        self.assertEqual([r["plugin"] for r in every], ["vault"])

        self.save(url="https://v.test", api_key="tok")
        self.check()

        self.assertEqual(
            self.client.get(
                "/api/v1/connections/deploy/vault/check", headers=self.h()
            ).json()["status"],
            "connected",
        )

    def test_without_options_it_is_not_configured(self):
        self.assertEqual(self.check().json()["status"], "not_configured")

    def test_a_plugin_that_raises_is_an_error_not_a_500(self):
        self.save(url="https://v.test", api_key="boom")

        got = self.check()

        self.assertEqual(got.status_code, 200)
        self.assertEqual(got.json()["status"], "error")
        self.assertIn("down", got.json()["detail"])

    def test_an_unknown_plugin_or_one_without_a_check_is_a_404(self):
        self.assertEqual(self.check("nope").status_code, 404)
        self.assertEqual(self.check("plain").status_code, 404)

    def test_only_who_manages_the_organization_can_run_it(self):
        with self.app.state.db.session() as s:
            seat_everywhere(s, "viewer")

        self.client.get("/api/v1/me", headers=self.h())
        got = self.check()

        self.assertEqual(got.status_code, 403)

    def test_one_organization_never_reads_the_others_result(self):
        self.save(url="https://v.test", api_key="tok")
        self.check()

        from app.core.db.models import Organization, PluginCheck

        with self.app.state.db.session() as s:
            s.add(Organization(id="org-b", name="Beta", slug="beta"))
            s.commit()
            rows = s.query(PluginCheck).filter_by(organization_id="org-b").all()

        self.assertEqual(rows, [])

    def test_saving_options_queues_a_check_only_for_a_plugin_that_has_one(self):
        from app.core.db.models import Job

        self.save(url="https://v.test", api_key="tok")
        self.client.put(
            "/api/v1/plugins/plain/options",
            json={"options": {"url": "x"}},
            headers=self.h(),
        )

        with self.app.state.db.session() as s:
            jobs = s.query(Job).filter_by(kind=Kind.CONNECTION_CHECK).all()

        self.assertEqual(len(jobs), 1)
        self.assertEqual(jobs[0].organization_id, self.org["id"])
        self.assertEqual(json.loads(jobs[0].payload)["plugin"], "vault")

        self.save(url="https://v.test", api_key="tok2")

        with self.app.state.db.session() as s:
            self.assertEqual(
                s.query(Job).filter_by(kind=Kind.CONNECTION_CHECK).count(), 1
            )

    def test_the_job_runs_the_check_and_stores_it(self):
        from app.core.db.models import Job
        from app.services.jobs.handlers import JobHandlers
        from app.services.jobs.registry import JobServices

        self.save(url="https://v.test", api_key="bad")

        with self.app.state.db.session() as s:
            payload = json.loads(
                s.query(Job).filter_by(kind=Kind.CONNECTION_CHECK).one().payload
            )

        patcher = mock.patch(
            "app.services.jobs.handlers.settings",
            mock.Mock(api=mock.Mock(public_url="https://ap.example.com")),
        )
        patcher.start()
        self.addCleanup(patcher.stop)
        handlers = JobHandlers.of(
            JobServices(self.app.state.db, self.app.state.sealer, mock.Mock())
        )
        done = handlers.connection_check(payload)

        self.assertEqual(done, {"plugin": "vault", "status": "unauthorized"})

    def test_the_daily_sweep_queues_every_organization_with_options_and_the_next_sweep(
        self,
    ):
        from app.core.db.models import Job
        from app.services.integrations.plugins import ConnectionSweep
        from app.services.jobs import JobQueue

        self.save(url="https://v.test", api_key="tok")
        self.client.put(
            "/api/v1/plugins/plain/options",
            json={"options": {"url": "x"}},
            headers=self.h(),
        )
        queue = JobQueue(self.app.state.db)

        with self.app.state.db.session() as s:
            for job in s.query(Job).filter_by(kind=Kind.CONNECTION_CHECK):
                s.delete(job)
            s.commit()

        done = ConnectionSweep(self.app.state.db, queue).run()

        with self.app.state.db.session() as s:
            checks = s.query(Job).filter_by(kind=Kind.CONNECTION_CHECK).all()
            sweeps = (
                s.query(Job)
                .filter_by(kind=Kind.CONNECTION_SWEEP, status="queued")
                .count()
            )

        self.assertEqual(done, {"checks": 1})
        self.assertEqual(len(checks), 1)
        self.assertEqual(sweeps, 1)

    def test_the_catalog_says_which_plugins_can_be_checked(self):
        rows = {
            p["slug"]: p
            for p in self.client.get("/api/v1/plugins", headers=self.h()).json()[
                "plugins"
            ]
        }

        self.assertTrue(rows["vault"]["checks"])
        self.assertFalse(rows["plain"]["checks"])
