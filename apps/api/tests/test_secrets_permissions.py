"""Who may do what on an app's secrets: every role against every action and scope criticality, the API-token scopes, the legacy `secrets.manage` and that no answer carries a value."""

from __future__ import annotations

import unittest

from action_platform.core.access import (
    can,
    expand_permissions,
    grantable_scopes,
    scope_allows,
)
from tests.roles import MANAGERS, RELEASERS, ROLES
from tests.secrets_support import SECRETS, VALUE, SecretsCase

try:
    from fastapi.testclient import TestClient
except ImportError:
    TestClient = None

TOKENS = SECRETS + "/runtime-tokens"
VIEWERS = (*RELEASERS, "developer")
CRITICALITIES = ("low", "medium", "high")
SPLIT = (
    "secrets.view",
    "secrets.write",
    "secrets.delete",
    "secrets.token",
    "secrets.audit",
)


class GrantsTest(unittest.TestCase):
    def test_each_role_holds_its_part_of_the_split(self):
        expected = {
            "owner": set(SPLIT),
            "admin": set(SPLIT),
            "maintainer": set(SPLIT),
            "deployer": {"secrets.view", "secrets.write"},
            "developer": {"secrets.view", "secrets.write"},
            "viewer": set(),
            "member": set(),
        }

        for role, held in expected.items():
            with self.subTest(role=role):
                self.assertEqual({p for p in SPLIT if can(role, p)}, held)

    def test_token_scopes_carry_the_split(self):
        cases = {
            ("read",): {"secrets.view"},
            ("read", "write"): {"secrets.view", "secrets.write"},
            ("read", "release"): set(SPLIT),
            ("read", "admin"): set(SPLIT),
            ("write",): set(),
        }

        for scopes, held in cases.items():
            with self.subTest(scopes=scopes):
                self.assertEqual(
                    {p for p in SPLIT if scope_allows(list(scopes), p)}, held
                )

    def test_the_legacy_name_holds_only_with_every_split_permission(self):
        for role in ("owner", "admin", "maintainer"):
            self.assertTrue(can(role, "secrets.manage"), role)

        for role in ("deployer", "developer", "viewer", "member", None):
            self.assertFalse(can(role, "secrets.manage"), role)

        self.assertTrue(scope_allows(["read", "release"], "secrets.manage"))
        self.assertFalse(scope_allows(["read", "write"], "secrets.manage"))
        self.assertEqual(
            expand_permissions(["app.release", "secrets.manage", "secrets.view"]),
            ["app.release", *SPLIT],
        )

    def test_the_split_grants_no_new_token_scope(self):
        expected = {
            "maintainer": ["read", "write", "release", "admin"],
            "deployer": ["read", "write", "release"],
            "developer": ["read", "write"],
            "viewer": ["read"],
        }

        for role, scopes in expected.items():
            with self.subTest(role=role):
                self.assertEqual(grantable_scopes(role), scopes)


@unittest.skipUnless(TestClient, "fastapi is not installed")
class MatrixTest(SecretsCase):
    def criticality(self, value: str) -> None:
        from sqlalchemy import update

        from app.core.db.models.scopes import Scope

        with self.app.state.db.session() as s:
            s.execute(
                update(Scope)
                .where(Scope.app_id == "a1", Scope.name == "prod")
                .values(criticality=value)
            )

    def seed(self) -> dict:
        self.as_role("owner")
        low = self.created(name="LOW", scopes=("dev",))
        high = self.created(name="HIGH", scopes=("prod",))
        token = self.client.post(TOKENS, json={"scope": "dev"}, headers=self.h())
        assert token.status_code == 201, token.text

        return {"low": low["id"], "high": high["id"], "token": token.json()["id"]}

    def actions(self, ids: dict) -> dict:
        one = f"{SECRETS}/{{}}"
        put = {"value": "next"}

        return {
            "list": lambda: self.client.get(SECRETS, headers=self.h()),
            "get": lambda: self.client.get(one.format(ids["low"]), headers=self.h()),
            "create_low": lambda: self.create(name="NEW_LOW", scopes=("dev",)),
            "create_high": lambda: self.create(name="NEW_HIGH", scopes=("prod",)),
            "update_low": lambda: self.client.put(
                one.format(ids["low"]), json=put, headers=self.h()
            ),
            "update_high": lambda: self.client.put(
                one.format(ids["high"]), json=put, headers=self.h()
            ),
            "move_to_high": lambda: self.client.put(
                one.format(ids["low"]),
                json={**put, "scopes": ["dev", "prod"]},
                headers=self.h(),
            ),
            "retry_low": lambda: self.client.post(
                one.format(ids["low"]) + "/scopes/dev/retry",
                json={},
                headers=self.h(),
            ),
            "retry_high": lambda: self.client.post(
                one.format(ids["high"]) + "/scopes/prod/retry",
                json={},
                headers=self.h(),
            ),
            "access_log": lambda: self.client.get(
                SECRETS + "/access-log", headers=self.h()
            ),
            "list_tokens": lambda: self.client.get(TOKENS, headers=self.h()),
            "issue_token": lambda: self.client.post(
                TOKENS, json={"scope": "dev"}, headers=self.h()
            ),
            "revoke_token": lambda: self.client.delete(
                f"{TOKENS}/{ids['token']}", headers=self.h()
            ),
            "delete": lambda: self.client.delete(
                one.format(ids["low"]), headers=self.h()
            ),
        }

    @staticmethod
    def allowed(action: str, criticality: str) -> tuple[str, ...]:
        writers = VIEWERS if criticality == "low" else RELEASERS

        return {
            "list": VIEWERS,
            "get": VIEWERS,
            "list_tokens": VIEWERS,
            "create_low": VIEWERS,
            "update_low": VIEWERS,
            "retry_low": VIEWERS,
            "create_high": writers,
            "update_high": writers,
            "move_to_high": writers,
            "retry_high": writers,
            "delete": MANAGERS,
            "issue_token": MANAGERS,
            "revoke_token": MANAGERS,
            "access_log": MANAGERS,
        }[action]

    def check(self, role: str, criticality: str) -> None:
        ids = self.seed()
        self.as_role(role)

        for action, call in self.actions(ids).items():
            with self.subTest(role=role, criticality=criticality, action=action):
                res = call()
                allowed = role in self.allowed(action, criticality)

                if role == "teamless":
                    self.assertEqual(res.status_code, 404, res.text)
                elif allowed:
                    self.assertLess(res.status_code, 300, res.text)
                else:
                    self.assertEqual(res.status_code, 403, res.text)

                self.assertNotIn(VALUE, res.text)

    def test_every_role_action_and_criticality(self):
        self.ready()

        for criticality in CRITICALITIES:
            self.criticality(criticality)

            for role in ROLES:
                self.check(role, criticality)
                self.as_role("owner")

                for row in self.client.get(SECRETS, headers=self.h()).json()["items"]:
                    self.client.delete(f"{SECRETS}/{row['id']}", headers=self.h())


@unittest.skipUnless(TestClient, "fastapi is not installed")
class TokenScopesTest(SecretsCase):
    def setUp(self):
        super().setUp()
        self.ready()
        self.criticality_high()
        self.seeded = self.created(name="SEED", scopes=("dev",))

    def criticality_high(self) -> None:
        from sqlalchemy import update

        from app.core.db.models.scopes import Scope

        with self.app.state.db.session() as s:
            s.execute(
                update(Scope)
                .where(Scope.app_id == "a1", Scope.name == "prod")
                .values(criticality="high")
            )

    def calls(self, token: str) -> dict[str, int]:
        h = {"Authorization": f"Bearer {token}"}
        one = f"{SECRETS}/{self.seeded['id']}"
        name = token[-6:].upper().replace("-", "_").replace(".", "_")

        return {
            "list": self.client.get(SECRETS, headers=h).status_code,
            "create_low": self.client.post(
                SECRETS,
                json={"name": f"L_{name}", "value": VALUE, "scopes": ["dev"]},
                headers=h,
            ).status_code,
            "create_high": self.client.post(
                SECRETS,
                json={"name": f"H_{name}", "value": VALUE, "scopes": ["prod"]},
                headers=h,
            ).status_code,
            "access_log": self.client.get(
                SECRETS + "/access-log", headers=h
            ).status_code,
            "issue_token": self.client.post(
                TOKENS, json={"scope": "dev"}, headers=h
            ).status_code,
            "get": self.client.get(one, headers=h).status_code,
        }

    def test_each_scope_reaches_its_part(self):
        cases = {
            "read": {"list": 200, "get": 200, "create_low": 403, "create_high": 403},
            "read write": {"create_low": 201, "create_high": 403, "access_log": 403},
            "read release": {
                "create_low": 201,
                "create_high": 201,
                "access_log": 200,
                "issue_token": 201,
            },
            "read admin": {"create_low": 201, "access_log": 200, "issue_token": 201},
        }

        for scope, expected in cases.items():
            with self.subTest(scope=scope):
                got = self.calls(self.token(scope))

                self.assertEqual({k: got[k] for k in expected}, expected)

    def test_a_developer_token_with_release_still_writes_only_low_scopes(self):
        token = self.token("read write release")
        self.as_role("developer")
        got = self.calls(token)

        self.assertEqual((got["create_low"], got["create_high"]), (201, 403))
        self.assertEqual((got["access_log"], got["issue_token"]), (403, 403))


if __name__ == "__main__":
    unittest.main()
