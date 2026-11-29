"""Organization AI settings: opt-in with a sealed, write-only key; the factory builds a provider only when on."""

from __future__ import annotations

import logging

from action_platform.providers.ai import GrokProvider
from app.core.errors import Forbidden
from app.repositories.ai import AiStore
from app.services.ai import ProviderFactory
from tests.test_access import GateCase

BASE = "/api/v1/settings/ai"
KEY = "xai-0123456789abcdefWXYZ"


class AiSettingsTest(GateCase):
    def put(self, **body):
        return self.client.put(BASE, json={"enabled": True, **body}, headers=self.h())

    def provider(self, env=None):
        with self.app.state.db.session() as s:
            return ProviderFactory(
                AiStore(s, self.app.state.sealer), env or {}
            ).for_organization(self.org["id"])

    def test_off_by_default_with_grok_as_the_provider(self):
        view = self.client.get(BASE, headers=self.h()).json()

        self.assertEqual(
            (view["enabled"], view["available"], view["has_key"], view["provider"]),
            (False, False, False, "xai"),
        )
        self.assertEqual(view["effective_model"], GrokProvider.default_model)
        self.assertEqual(view["providers"][0]["name"], "xai")
        self.assertIsNone(self.provider())

    def test_enabling_needs_a_key(self):
        refused = self.put()

        self.assertEqual(refused.status_code, 400)
        self.assertIn("API key", refused.json()["detail"])

    def test_the_key_is_sealed_and_never_returned_or_logged(self):
        with self.assertLogs(level=logging.DEBUG) as logs:
            logging.getLogger("probe").debug("start")
            saved = self.put(api_key=KEY, model="grok-4.6", monthly_token_limit=1000)

        self.assertEqual(saved.status_code, 200, saved.text)
        view = saved.json()
        self.assertNotIn(KEY, saved.text)
        self.assertNotIn(KEY, "\n".join(logs.output))
        self.assertEqual(
            (view["available"], view["has_key"], view["key_hint"], view["model"]),
            (True, True, "WXYZ", "grok-4.6"),
        )
        self.assertNotIn(KEY, self.client.get(BASE, headers=self.h()).text)

        with self.app.state.db.session() as s:
            row = AiStore(s, self.app.state.sealer).of(self.org["id"])
            self.assertNotIn(KEY, row.key_encrypted)
            self.assertEqual(
                AiStore(s, self.app.state.sealer).key_of(self.org["id"]), KEY
            )

        provider = self.provider()
        self.assertIsInstance(provider, GrokProvider)
        self.assertEqual((provider.api_key, provider.model), (KEY, "grok-4.6"))

    def test_saving_without_a_key_keeps_the_stored_one(self):
        self.put(api_key=KEY)
        again = self.put(model="")

        self.assertTrue(again.json()["has_key"])
        self.assertEqual(self.provider().api_key, KEY)

    def test_the_model_falls_back_to_the_environment_then_the_default(self):
        self.put(api_key=KEY)

        self.assertEqual(
            self.provider({"AP_AI_MODEL": "grok-4.5"}).model,
            "grok-4.5",
        )
        self.assertEqual(self.provider().model, "grok-4.7")

    def test_turning_off_or_removing_the_key_disables_the_provider(self):
        self.put(api_key=KEY)
        self.put(enabled=False)
        self.assertIsNone(self.provider())

        self.put(enabled=True)
        removed = self.client.delete(f"{BASE}/key", headers=self.h()).json()
        self.assertEqual((removed["enabled"], removed["has_key"]), (False, False))
        self.assertIsNone(self.provider())

    def test_unknown_provider_bad_model_and_negative_limit_are_refused(self):
        self.assertEqual(self.put(api_key=KEY, provider="nope").status_code, 400)
        self.assertEqual(self.put(api_key=KEY, model="no spaces").status_code, 400)
        self.assertEqual(self.put(api_key=KEY, monthly_token_limit=-1).status_code, 422)
        self.assertEqual(self.put(api_key="  ").status_code, 400)

    def test_viewers_read_but_cannot_change(self):
        from app.core.db.models import Member

        with self.app.state.db.session() as s:
            s.query(Member).update({"role": "viewer"})

        self.assertEqual(self.client.get(BASE, headers=self.h()).status_code, 200)
        self.assertEqual(self.put(api_key=KEY).status_code, 403)
        self.assertEqual(
            self.client.delete(f"{BASE}/key", headers=self.h()).status_code, 403
        )

    def test_the_monthly_limit_refuses_once_spent(self):
        self.put(api_key=KEY, monthly_token_limit=100)

        with self.app.state.db.session() as s:
            store = AiStore(s, self.app.state.sealer)
            factory = ProviderFactory(store, {})
            factory.check_budget(self.org["id"])
            store.add_usage(self.org["id"], 60, 40)

            with self.assertRaises(Forbidden):
                factory.check_budget(self.org["id"])

        usage = self.client.get(BASE, headers=self.h()).json()["usage"]
        self.assertEqual((usage["total"], usage["calls"]), (100, 1))
