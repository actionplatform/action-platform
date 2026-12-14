from __future__ import annotations

import unittest
from datetime import datetime, timedelta, timezone

from tests.secrets_support import SECRETS, SecretsCase

try:
    from fastapi.testclient import TestClient
except ImportError:
    TestClient = None

TOKENS = SECRETS + "/runtime-tokens"
RUNTIME = "/api/v1/runtime/secrets"
POLICY = "/api/v1/services/secrets/policy"


def _now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _at(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00")).replace(tzinfo=None)


@unittest.skipUnless(TestClient, "fastapi is not installed")
class TokenExpiryTest(SecretsCase):
    def setUp(self):
        super().setUp()
        self.ready()
        self.created(name="DB_URL", scopes=("dev",))

    def issue(self, **body):
        return self.client.post(TOKENS, json={"scope": "dev", **body}, headers=self.h())

    def read(self, token: str):
        return self.client.get(RUNTIME, headers={"Authorization": f"Bearer {token}"})

    def expire(self, token_id: str) -> None:
        from app.modules.services.models.secrets import RuntimeToken

        with self.app.state.db.session() as s:
            s.get(RuntimeToken, token_id).expires_at = datetime(2020, 1, 1)

    def test_a_token_without_expiry_lives_ninety_days(self):
        issued = self.issue().json()
        left = _at(issued["expires_at"]) - _now()

        self.assertTrue(timedelta(days=89, hours=23) < left <= timedelta(days=90))
        self.assertEqual(self.read(issued["token"]).status_code, 200)

    def test_expires_in_days_sets_the_expiry_shown_in_the_list(self):
        issued = self.issue(expires_in_days=7).json()
        listed = self.client.get(TOKENS, headers=self.h()).json()["items"][0]
        left = _at(issued["expires_at"]) - _now()

        self.assertEqual(listed["expires_at"], issued["expires_at"])
        self.assertTrue(timedelta(days=6, hours=23) < left <= timedelta(days=7))

    def test_an_expired_token_answers_like_a_revoked_one(self):
        expired = self.issue().json()
        revoked = self.issue().json()
        self.expire(expired["id"])
        self.client.delete(f"{TOKENS}/{revoked['id']}", headers=self.h())

        late, gone = self.read(expired["token"]), self.read(revoked["token"])

        self.assertEqual((late.status_code, gone.status_code), (401, 401))
        self.assertEqual(late.json(), gone.json())

    def test_expires_in_days_is_bounded(self):
        self.assertEqual(self.issue(expires_in_days=0).status_code, 422)
        self.assertEqual(self.issue(expires_in_days=3651).status_code, 422)


@unittest.skipUnless(TestClient, "fastapi is not installed")
class SecretPolicyTest(SecretsCase):
    def setUp(self):
        super().setUp()
        self.ready()

    def put(self, days):
        return self.client.put(
            POLICY, json={"runtime_token_max_days": days}, headers=self.h()
        )

    def test_no_policy_reads_as_unlimited(self):
        res = self.client.get(POLICY, headers=self.h())

        self.assertEqual(res.status_code, 200, res.text)
        self.assertIsNone(res.json()["runtime_token_max_days"])

    def test_the_cap_refuses_a_longer_token_and_bounds_one_without_expiry(self):
        self.assertEqual(self.put(30).json()["runtime_token_max_days"], 30)

        longer = self.client.post(
            TOKENS, json={"scope": "dev", "expires_in_days": 31}, headers=self.h()
        )
        bounded = self.client.post(TOKENS, json={"scope": "dev"}, headers=self.h())
        shorter = self.client.post(
            TOKENS, json={"scope": "dev", "expires_in_days": 2}, headers=self.h()
        )
        left = _at(bounded.json()["expires_at"]) - _now()

        self.assertEqual(longer.status_code, 422, longer.text)
        self.assertIn("30 days", longer.text)
        self.assertTrue(timedelta(days=29, hours=23) < left <= timedelta(days=30))
        self.assertEqual(shorter.status_code, 201, shorter.text)

    def test_lifting_the_cap_brings_back_the_ninety_day_default(self):
        self.put(30)
        self.put(None)

        issued = self.client.post(TOKENS, json={"scope": "dev"}, headers=self.h())
        left = _at(issued.json()["expires_at"]) - _now()

        self.assertTrue(timedelta(days=89, hours=23) < left <= timedelta(days=90))

    def test_a_cap_past_ninety_days_applies_to_a_token_without_expiry(self):
        self.put(365)

        issued = self.client.post(TOKENS, json={"scope": "dev"}, headers=self.h())
        left = _at(issued.json()["expires_at"]) - _now()

        self.assertTrue(timedelta(days=364, hours=23) < left <= timedelta(days=365))

    def test_only_organization_managers_read_or_change_it(self):
        self.as_role("developer")

        self.assertEqual(self.client.get(POLICY, headers=self.h()).status_code, 403)
        self.assertEqual(self.put(30).status_code, 403)
