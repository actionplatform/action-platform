"""A freeze holds a deploy whenever it runs, not only when it is asked for: a deploy job queued before the freeze, or by a change run, ships nothing while it holds the scope, and a pending deploy request it now holds is cancelled; a hotfix release still passes and waits for its approval."""

from __future__ import annotations

import json
from datetime import timedelta

from tests.roles import RELEASERS
from tests.test_approval_gate import ApprovalCase


class FreezeAtRunCase(ApprovalCase):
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

    def hotfix(self) -> None:
        from app.core.db.models import Release

        with self.app.state.db.session() as s:
            s.get(Release, self.release_id).shape = "hotfix"

    def deploy_job(self) -> dict:
        from sqlalchemy import select

        from app.core.db.models import Job
        from app.services.jobs.kinds import Kind

        with self.app.state.db.session() as s:
            job = s.scalars(select(Job).where(Job.kind == Kind.DEPLOY)).one()

            return {"status": job.status, "error": job.error or ""}


class QueuedBeforeTheFreezeTest(FreezeAtRunCase):
    def test_a_deploy_queued_before_a_freeze_ships_nothing_once_it_holds(self):
        for role in RELEASERS:
            with self.subTest(role=role):
                self.clear()
                self.unfreeze()
                self.as_role(role)
                self.assertEqual(self.deploy().status_code, 202)
                self.freeze()

                self.work()

                job = self.deploy_job()
                self.assertEqual(job["status"], "failed")
                self.assertIn("scope.freeze", job["error"])
                self.assertEqual(self.deployments(), [])
                self.assertNotIn("deploy", [c for c, _ in self.target.ops.calls])

    def test_a_deploy_job_queued_without_the_gate_is_held_the_same(self):
        from app.services.jobs import JobQueue
        from app.services.jobs.kinds import Kind

        self.freeze()
        JobQueue(self.app.state.db).enqueue(
            Kind.DEPLOY,
            {
                "path": f"apps/{self.registry_id}/deploy",
                "method": "POST",
                "body": {"stage": "prod", "version": "1.2.3", "dry_run": False},
                "registry_id": self.registry_id,
                "organization_id": self.org["id"],
                "app_id": "a1",
                "user_id": self.user_id,
            },
            organization_id=self.org["id"],
            app_id="a1",
        )

        self.work()

        self.assertEqual(self.deploy_job()["status"], "failed")
        self.assertEqual(self.deployments(), [])

    def test_a_deploy_resumed_after_it_began_finishes_what_it_started(self):
        from sqlalchemy import select

        from app.core.db.models import Deployment, Job
        from app.services.jobs.kinds import Kind

        self.assertEqual(self.deploy().status_code, 202)

        with self.app.state.db.session() as s:
            job = s.scalars(select(Job).where(Job.kind == Kind.DEPLOY)).one()
            s.add(
                Deployment(
                    id="d-started",
                    app_id="a1",
                    target="mock",
                    kind="mock",
                    version="v1.2.3",
                    stage="prod",
                    status="running",
                    executor="platform",
                    external_ref="",
                    job_id=job.id,
                )
            )

        self.freeze()
        self.work()

        self.assertEqual(self.deploy_job()["status"], "done")

    def test_a_scope_the_freeze_does_not_hold_still_deploys(self):
        self.assertEqual(self.deploy().status_code, 202)
        self.freeze(("critical",))

        self.work()

        self.assertEqual(self.deploy_job()["status"], "done")

    def test_a_request_opened_before_the_freeze_is_cancelled_with_its_job(self):
        self.policy("deploy_high_medium")
        id = self.requested()
        self.freeze()

        self.work()

        found = self.request(id, self.bea)
        self.assertEqual(found["status"], "cancelled")
        self.assertIn("scope.freeze", found["reason"])


class ApprovedDuringTheFreezeTest(FreezeAtRunCase):
    def test_a_waiting_deploy_is_cancelled_when_a_freeze_starts_holding_it(self):
        self.policy("deploy_high_medium")
        id = self.requested()
        self.work()
        self.assertEqual(self.deployment()["status"], "awaiting_approval")
        self.freeze()

        res = self.decide(id, self.bea)

        self.assertEqual(res.status_code, 409, res.text)
        self.assertIn("freeze", res.text)
        self.assertEqual(self.request(id, self.bea)["status"], "cancelled")
        self.work()
        self.assertEqual(self.deployment()["status"], "aborted")
        self.assertNotIn("deploy_new", [c for c, _ in self.target.ops.calls])

    def test_a_hotfix_waiting_during_the_freeze_is_approved_and_ships(self):
        self.freeze()
        self.hotfix()
        id = self.requested(reason="checkout is down")
        self.work()
        self.assertEqual(self.deployment()["status"], "awaiting_approval")

        self.assertEqual(self.decide(id, self.bea).json()["status"], "approved")
        self.work()
        self.assertEqual(self.deployment()["status"], "success")
