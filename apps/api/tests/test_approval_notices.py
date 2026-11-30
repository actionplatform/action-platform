"""What an approval request tells people: its events, the e-mail to each approver when it opens and before it expires, the e-mail to its requester when it ends, and the sweep that expires, cancels and reminds."""

from __future__ import annotations

import json
import unittest
from datetime import timedelta

from tests.test_approval_gate import ApprovalCase

try:
    from fastapi.testclient import TestClient
except ImportError:
    TestClient = None


class Outbox:
    def __init__(self) -> None:
        self.sent: list = []

    def send(self, mail) -> None:
        self.sent.append(mail)


@unittest.skipUnless(TestClient, "fastapi is not installed")
class NoticeCase(ApprovalCase):
    def setUp(self):
        super().setUp()
        self.setenv("AP_PUBLIC_URL", "https://ap.example.com")
        self.outbox = Outbox()
        self.patch(
            "app.modules.governance.services.approvals.notices.mailer_from_env",
            value=lambda env: self.outbox,
        )

    def events(self, id: str) -> list[tuple[str, dict]]:
        from sqlalchemy import select

        from app.modules.governance.models import ApprovalEvent

        with self.app.state.db.session() as s:
            return [
                (e.kind, json.loads(e.payload))
                for e in s.scalars(
                    select(ApprovalEvent)
                    .where(ApprovalEvent.request_id == id)
                    .order_by(ApprovalEvent.at)
                )
            ]

    def to(self) -> list[tuple[str, str]]:
        return [(m.to, m.subject) for m in self.outbox.sent]

    def sweep(self) -> None:
        from app.modules.governance.services.approvals import (
            ApprovalRequests,
            ApprovalSweep,
        )
        from app.services.jobs import JobQueue

        queue = JobQueue(self.app.state.db)
        ApprovalSweep(
            self.app.state.db, queue, ApprovalRequests(self.app.state.db, queue)
        ).run()
        self.work()

    def expires_in(self, id: str, delta: timedelta) -> None:
        from app.core.shared.clock import now
        from app.modules.governance.models import ApprovalRequest

        with self.app.state.db.session() as s:
            s.get(ApprovalRequest, id).expires_at = now() + delta


class OpenedTest(NoticeCase):
    def test_each_approver_gets_an_email_that_only_links_to_the_request(self):
        self.policy("deploy_high_medium", roles=["maintainer", "deployer"])
        id = self.requested(token=self.caio)
        self.work()

        self.assertEqual(
            sorted(self.to()),
            [
                ("ana@example.com", "Approval needed: deploy demo 1.2.3 → prod"),
                ("bea@example.com", "Approval needed: deploy demo 1.2.3 → prod"),
            ],
        )
        self.assertNotIn("caio@example.com", [to for to, _ in self.to()])
        mail = self.outbox.sent[0]
        self.assertIn(f"https://ap.example.com/approvals/{id}", mail.text)
        self.assertIn("Nothing is approved from this e-mail", mail.text)
        self.assertIn("Readiness for prod: ok", mail.text)
        self.assertIn("Dry run: ok", mail.text)
        self.assertNotIn("approve?", mail.html or "")
        self.assertEqual([k for k, _ in self.events(id)], ["approval.requested"])
        self.assertIsNotNone(self.request(id, self.bea)["emailed_at"])

    def test_the_policy_can_keep_approvers_off_email(self):
        from app.core.db.models import Project
        from app.modules.governance.services.approvals import PolicyService

        with self.app.state.db.session() as s:
            PolicyService(s).save(
                self.org["id"],
                s.get(Project, "p1"),
                {"email_approvers": False, "no_self_approval": True},
                [
                    {
                        "action": "deploy_high_medium",
                        "enabled": True,
                        "roles": ["maintainer"],
                    }
                ],
                None,
            )

        id = self.requested()
        self.work()

        self.assertEqual(self.outbox.sent, [])
        self.assertEqual([k for k, _ in self.events(id)], ["approval.requested"])

    def test_the_event_carries_what_a_plugin_needs(self):
        self.policy("deploy_high_medium")
        id = self.requested()
        self.work()

        _, payload = self.events(id)[0]
        self.assertEqual(payload["kind"], "approval.requested")
        self.assertEqual(payload["request"]["id"], id)
        self.assertEqual(payload["request"]["status"], "pending")
        self.assertEqual(payload["request"]["scope"], "prod")
        self.assertEqual(payload["project"]["slug"], "web")
        self.assertEqual(payload["app"]["name"], "demo")
        self.assertEqual(payload["requested_by"]["user_id"], self.user_id)
        self.assertEqual(payload["approvers"], [{"user_id": "bea", "name": "Bea"}])
        self.assertTrue(payload["request"]["url"].endswith(f"/approvals/{id}"))


class OutcomeMailTest(NoticeCase):
    def test_the_requester_hears_of_the_decision(self):
        self.policy("deploy_high_medium")
        id = self.requested()
        self.work()
        self.outbox.sent.clear()

        self.decide(id, self.bea, "reject", "not today")
        self.work()

        self.assertEqual(
            self.to(), [("ana@example.com", "Rejected: deploy demo 1.2.3 → prod")]
        )
        self.assertIn("not today", self.outbox.sent[0].text)
        self.assertEqual(
            [k for k, _ in self.events(id)], ["approval.requested", "approval.decided"]
        )

    def test_an_approval_needing_more_decides_nothing_yet(self):
        self.policy("deploy_high_medium", roles=["maintainer", "deployer"], required=2)
        id = self.requested(token=self.person("dora", "Dora", "deployer"))
        self.work()

        self.decide(id, self.bea)
        self.assertEqual([k for k, _ in self.events(id)], ["approval.requested"])
        self.decide(id, self.caio)
        self.assertEqual(self.events(id)[-1][0], "approval.decided")


class SweepTest(NoticeCase):
    def test_a_request_past_its_time_expires_and_its_requester_hears(self):
        self.policy("deploy_high_medium")
        id = self.requested()
        self.work()
        self.outbox.sent.clear()
        self.expires_in(id, -timedelta(minutes=1))

        self.sweep()

        self.assertEqual(self.request(id)["status"], "expired")
        self.assertEqual(self.deployment()["status"], "aborted")
        self.assertEqual(self.events(id)[-1][0], "approval.cancelled")
        self.assertEqual(self.events(id)[-1][1]["request"]["status"], "expired")
        self.assertEqual(
            self.to(), [("ana@example.com", "Expired: deploy demo 1.2.3 → prod")]
        )

    def test_approvers_get_one_reminder_before_it_expires(self):
        self.policy("deploy_high_medium")
        id = self.requested()
        self.work()
        self.outbox.sent.clear()

        self.expires_in(id, timedelta(hours=5))
        self.sweep()
        self.assertEqual(self.outbox.sent, [])

        self.expires_in(id, timedelta(hours=1))
        self.sweep()
        self.sweep()

        self.assertEqual(
            self.to(),
            [
                (
                    "bea@example.com",
                    "Reminder: approval needed: deploy demo 1.2.3 → prod",
                )
            ],
        )
        self.assertEqual(self.events(id)[-1][0], "approval.expiring")

    def test_a_new_release_cancels_it_without_anyone_opening_it(self):
        from app.repositories.releases import ReleaseStore

        self.policy("deploy_high_medium")
        id = self.requested()
        self.work()

        with self.app.state.db.session() as s:
            ReleaseStore(s).ensure("a1", "v1.3.0", "git")

        self.sweep()

        self.assertEqual(self.request(id)["status"], "cancelled")
        self.assertEqual(self.events(id)[-1][0], "approval.cancelled")
        self.assertIn("Cancelled", self.to()[-1][1])

    def test_without_smtp_nothing_is_sent_and_nothing_fails(self):
        self.patch(
            "app.modules.governance.services.approvals.notices.mailer_from_env",
            value=lambda env: None,
        )
        self.policy("deploy_high_medium")
        id = self.requested()
        self.work()

        self.assertEqual(self.request(id, self.bea)["emailed_at"], None)
        self.assertEqual([k for k, _ in self.events(id)], ["approval.requested"])
