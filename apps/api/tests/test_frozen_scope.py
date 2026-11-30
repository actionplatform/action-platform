"""A scope a freeze holds now stays held: its criticality cannot drop to one the freeze does not hold, nor can it be removed, by any role, directly or through an approved change, until the freeze lifts."""

from __future__ import annotations

import json
from datetime import timedelta

from tests.roles import MANAGERS, ROLES
from tests.test_approval_gate import BASE
from tests.test_approval_settings import SettingsCase


class FrozenScopeCase(SettingsCase):
    def freeze(self, criticalities: tuple[str, ...] = ("high", "critical")) -> None:
        from app.core.shared.clock import now
        from app.modules.governance.models import Freeze

        with self.app.state.db.session() as s:
            s.add(
                Freeze(
                    id="f-night",
                    organization_id=self.org["id"],
                    name="Night",
                    starts_at=now() - timedelta(hours=1),
                    ends_at=now() + timedelta(hours=1),
                    repeat="none",
                    criticalities=json.dumps(list(criticalities)),
                    app_ids="[]",
                )
            )

    def unfreeze(self) -> None:
        from sqlalchemy import delete

        from app.modules.governance.models import Freeze

        with self.app.state.db.session() as s:
            s.execute(delete(Freeze))

    def lower(self, name: str = "edge", criticality: str = "low", token=None):
        return self.client.put(
            f"{BASE}/scopes/{name}",
            json={"kind": "web", "criticality": criticality},
            headers=self.h(token),
        )

    def remove(self, name: str = "edge", token=None):
        return self.client.delete(f"{BASE}/scopes/{name}", headers=self.h(token))


class FrozenScopeTest(FrozenScopeCase):
    def test_no_role_lowers_a_frozen_scope_out_of_the_freeze(self):
        self.freeze()

        for role in ROLES:
            with self.subTest(role=role):
                self.as_role(role)
                res = self.lower()

                self.assertEqual(
                    res.status_code, self.expected(role, MANAGERS, 409), res.text
                )

                if res.status_code == 409:
                    self.assertEqual(res.json()["detail"]["code"], "frozen")
                    self.assertIn("scope.freeze", res.text)

        self.assertEqual(self.scope("edge")["criticality"], "critical")

    def test_no_role_removes_a_frozen_scope(self):
        self.freeze()

        for role in ROLES:
            with self.subTest(role=role):
                self.as_role(role)
                res = self.remove()

                self.assertEqual(
                    res.status_code, self.expected(role, MANAGERS, 409), res.text
                )

        self.assertIsNotNone(self.scope("edge"))

    def test_a_criticality_the_freeze_also_holds_is_allowed(self):
        self.freeze()

        self.assertEqual(self.lower(criticality="high").status_code, 200)

    def test_a_scope_the_freeze_does_not_hold_changes_freely(self):
        self.freeze()

        self.assertEqual(self.lower("dev", "test").status_code, 200)
        self.assertEqual(self.remove("dev").status_code, 204)

    def test_without_a_freeze_the_scope_changes(self):
        self.assertEqual(self.lower().status_code, 200)
        self.assertEqual(self.scope("edge")["criticality"], "low")


class FrozenHeldChangeTest(FrozenScopeCase):
    def test_a_change_approved_once_the_freeze_holds_the_scope_runs_nothing(self):
        self.policy("app_settings")
        id = self.held(self.lower())
        self.freeze()

        self.approve(id)

        self.assertEqual(self.scope("edge")["criticality"], "critical")
        outcome = self.request(id, self.bea)["snapshot"].get("outcome") or {}
        self.assertIn("freeze", json.dumps(outcome))

    def test_a_frozen_scope_opens_no_request(self):
        self.policy("app_settings")
        self.freeze()

        self.assertEqual(self.lower().status_code, 409)
        self.assertEqual(self.remove().status_code, 409)
