"""The counts behind the navigation badge: the same numbers as the list, without building the requests, per role."""

from __future__ import annotations

import unittest
from datetime import timedelta

from tests.roles import ROLES
from tests.test_approval_gate import APPROVE_ROLES, ApprovalCase

try:
    from fastapi.testclient import TestClient
except ImportError:
    TestClient = None


@unittest.skipUnless(TestClient, "fastapi is not installed")
class CountsTest(ApprovalCase):
    def counts(self, token: str | None = None) -> dict:
        res = self.client.get("/api/v1/approvals/counts", headers=self.h(token))
        self.assertEqual(res.status_code, 200, res.text)

        return res.json()

    def listed(self, token: str | None = None) -> dict:
        return self.client.get("/api/v1/approvals", headers=self.h(token)).json()[
            "counts"
        ]

    def test_the_counts_match_the_list_for_each_role(self):
        self.policy("deploy_high_medium", roles=list(APPROVE_ROLES))

        for role in ROLES:
            with self.subTest(role=role):
                self.clear()
                self.as_role(role)
                self.requested(token=self.caio)
                self.work()

                self.assertEqual(self.counts(), self.listed())
                self.assertEqual(
                    self.counts()["to_decide"], 1 if role in APPROVE_ROLES else 0
                )

    def test_the_requester_counts_it_pending_but_not_to_decide(self):
        self.policy("deploy_high_medium")
        self.requested()

        self.assertEqual(self.counts(), {"pending": 1, "history": 0, "to_decide": 0})
        self.assertEqual(
            self.counts(self.bea), {"pending": 1, "history": 0, "to_decide": 1}
        )

    def test_a_decided_request_leaves_to_decide_and_an_expired_one_pending(self):
        from app.core.shared.clock import now
        from app.modules.governance.models import ApprovalRequest

        self.policy("deploy_high_medium", roles=["maintainer", "deployer"], required=2)
        id = self.requested(token=self.caio)
        self.decide(id, self.bea)

        self.assertEqual(self.counts(self.bea)["to_decide"], 0)
        self.assertEqual(self.counts(self.bea)["pending"], 1)

        with self.app.state.db.session() as s:
            s.get(ApprovalRequest, id).expires_at = now() - timedelta(minutes=1)

        self.assertEqual(
            self.counts(self.bea), {"pending": 0, "history": 1, "to_decide": 0}
        )

    def test_the_counts_build_no_request(self):
        from unittest import mock

        from app.modules.governance.services.approvals import ApprovalRequests

        self.policy("deploy_high_medium")
        self.requested()

        with (
            mock.patch.object(
                ApprovalRequests, "views", side_effect=AssertionError("built")
            ),
            mock.patch.object(
                ApprovalRequests, "settle", side_effect=AssertionError("settled")
            ),
        ):
            self.assertEqual(self.counts(self.bea)["pending"], 1)
