"""Different scopes and apps deploy side by side: lock keys, claims that leave a slot to a job waiting on its CI run, and why a queued job waits."""

from __future__ import annotations

import json
import threading
import time
from datetime import timedelta
from unittest import mock

from action_platform.runtime import dispatch
from action_platform.testing.fixtures import TempCase
from app.services.jobs.kinds import Kind
from tests.support import migrated_url
from tests.test_access import GateCase


class ParallelCase(TempCase):
    def database(self):
        from app.core.db import Database

        return Database(migrated_url(self.tmp_path / "p.db"))

    def queue(self, db=None):
        from app.services.jobs import JobQueue

        return JobQueue(db or self.database())

    def follow(self, queue, id: str) -> None:
        from app.core.db.models import Job

        with queue.database.session() as s:
            job = s.get(Job, id)
            payload = json.loads(job.payload)
            payload["dispatched"] = {"ci": {"ref": "7"}}
            job.payload = json.dumps(payload)


class LockKeyTest(ParallelCase):
    def test_a_deploy_holds_its_app_and_scope_only(self):
        from app.services.jobs.locks import keys_of

        def deploy(app, stage):
            return keys_of(("deploy",), app, {"body": {"stage": stage}})

        self.assertNotEqual(deploy("a1", "test"), deploy("a1", "production"))
        self.assertNotEqual(deploy("a1", "test"), deploy("a2", "test"))
        self.assertEqual(deploy("a1", "test"), deploy("a1", "test"))
        self.assertEqual(deploy("a1", "test"), ["deploy:a1:test"])

    def test_deploys_to_two_scopes_hold_their_locks_together(self):
        from app.services.jobs.locks import JobLocks, keys_of

        locks = JobLocks(self.database())
        test = keys_of(("deploy",), "a1", {"body": {"stage": "test"}})
        prod = keys_of(("deploy",), "a1", {"body": {"stage": "production"}})

        with locks.hold(test) as first, locks.hold(prod) as second:
            self.assertEqual((first, second), (True, True))

            with locks.hold(test) as again:
                self.assertFalse(again)

    def test_a_release_and_a_deploy_of_one_app_do_not_share_a_lock(self):
        from app.services.jobs import handlers  # noqa: F401
        from app.services.jobs.locks import keys_of
        from app.services.jobs.registry import locks_of

        release = keys_of(locks_of(Kind.RELEASE), "a1", {})
        deploy = keys_of(locks_of(Kind.DEPLOY), "a1", {"body": {"stage": "test"}})

        self.assertFalse(set(release) & set(deploy))


class ClaimTest(ParallelCase):
    def test_a_deploy_following_its_run_leaves_the_organization_cap(self):
        queue = self.queue()

        for stage in ("test", "production"):
            queue.enqueue(
                Kind.DEPLOY,
                {"body": {"stage": stage}},
                organization_id="o1",
                app_id="a1",
            )

        first = queue.claim("w", org_cap=1)
        self.assertIsNone(queue.claim("w", org_cap=1))

        self.follow(queue, first.id)
        second = queue.claim("w", org_cap=1)

        self.assertIsNotNone(second)
        self.assertNotEqual(second.id, first.id)

    def test_running_work_still_counts_against_the_cap(self):
        queue = self.queue()

        for n in range(2):
            queue.enqueue(Kind.RELEASE, {}, organization_id="o1", app_id=f"a{n}")

        queue.claim("w", org_cap=1)

        self.assertIsNone(queue.claim("w", org_cap=1))

    def test_a_free_slot_ignores_jobs_that_only_wait_on_a_run(self):
        from app.services.jobs.worker import FOLLOWERS, Worker

        worker = Worker(self.database(), None, "w", registry=mock.Mock())

        self.assertFalse(worker.free(2, 2))
        worker.following.update({"j1", "j2"})
        self.assertTrue(worker.free(2, 2))
        self.assertFalse(worker.free(2 + FOLLOWERS, 2))


class WaitingTest(ParallelCase):
    def test_a_deferred_job_says_which_lock_and_which_job_holds_it(self):
        from app.services.jobs.worker import Worker

        db = self.database()
        queue = self.queue(db)
        holder = queue.enqueue(
            Kind.DEPLOY, {"body": {"stage": "test"}}, organization_id="o1", app_id="a1"
        )
        waiting = queue.enqueue(
            Kind.DEPLOY, {"body": {"stage": "test"}}, organization_id="o1", app_id="a1"
        )
        worker = Worker(db, None, "w", registry=mock.Mock())
        worker.handlers = {"deploy": lambda payload: {"ok": True}}
        queue.claim("w")

        from app.services.jobs.locks import JobLocks

        with JobLocks(db).hold(["deploy:a1:test"]):
            worker.handle(queue.claim("w"))

        found = queue.waiting(queue.get(waiting.id))

        self.assertIn("the deploy lock of scope test is held by deploy job", found)
        self.assertIn(holder.id[:8], found)
        self.assertIn("tries again at", found)

    def test_a_due_job_of_an_organization_at_its_cap_says_so(self):
        queue = self.queue()

        for n in range(3):
            queue.enqueue(Kind.RELEASE, {}, organization_id="o1", app_id=f"a{n}")

        queue.claim("w", org_cap=2)
        queue.claim("w", org_cap=2)
        left = queue.claim("w", org_cap=3)
        queue.defer(left.id, "w", timedelta(0))

        found = queue.waiting(queue.get(left.id), org_cap=2)

        self.assertIn("already runs 2 jobs; at most 2 run at once", found)

    def test_a_due_job_with_room_waits_for_a_worker_slot(self):
        queue = self.queue()
        job = queue.enqueue(Kind.RELEASE, {}, organization_id="o1", app_id="a1")

        self.assertIn("every worker slot is busy", queue.waiting(job, org_cap=4))

    def test_a_retry_says_what_failed(self):
        queue = self.queue()
        job = queue.enqueue(Kind.RELEASE, {}, organization_id="o1", app_id="a1")
        queue.claim("w")
        queue.fail(job.id, "RuntimeError: code host down")

        self.assertIn(
            "a retry after: RuntimeError: code host down",
            queue.waiting(queue.get(job.id)),
        )

    def test_a_running_job_does_not_wait(self):
        queue = self.queue()
        queue.enqueue(Kind.RELEASE, {}, app_id="a1")

        self.assertIsNone(queue.waiting(queue.claim("w")))


class FollowingWorkerTest(GateCase):
    def test_a_deploy_waiting_on_its_ci_run_leaves_its_slot_to_another_scope(self):
        from app.core.db.models import Job
        from app.services.jobs import JobQueue
        from app.services.jobs.worker import Worker

        self.register()
        queue = JobQueue(self.app.state.db)

        for stage in ("test", "staging", "production"):
            queue.enqueue(
                Kind.DEPLOY,
                {"body": {"stage": stage, "dry_run": False}},
                organization_id=self.org["id"],
                app_id="a1",
            )

        guard = threading.Lock()
        running = {"now": 0, "max": 0}

        def deploy(payload):
            with guard:
                running["now"] += 1
                running["max"] = max(running["max"], running["now"])

            journal = dispatch.current()
            journal.started("ci", {"ref": payload["body"]["stage"]})

            for _ in range(3):
                dispatch.pause(0.1)

            with guard:
                running["now"] -= 1

            return {"ok": True}

        worker = Worker(self.app.state.db, self.app.state.secrets, "test")
        worker.handlers = {"deploy": deploy}
        started = time.monotonic()
        worker.run(once=True, concurrency=2, kinds=[Kind.DEPLOY])

        self.assertEqual(running["max"], 3)
        self.assertLess(time.monotonic() - started, 2.0)

        with self.app.state.db.session() as s:
            self.assertEqual({j.status for j in s.query(Job)}, {"done"})

    def test_the_job_answer_says_why_it_is_queued(self):
        from app.services.jobs import JobQueue

        self.register()
        job = JobQueue(self.app.state.db).enqueue(
            Kind.RELEASE, {"user_id": "u"}, organization_id=self.org["id"], app_id="a1"
        )

        one = self.client.get(f"/api/v1/jobs/{job.id}", headers=self.h()).json()
        logs = self.client.get(f"/api/v1/jobs/{job.id}/logs", headers=self.h()).json()

        self.assertIn("every worker slot is busy", one["waiting"])
        self.assertEqual(logs["waiting"], one["waiting"])


class StackLockTest(ParallelCase):
    def handlers(self, db, keys):
        from app.services.jobs.context import JobContext
        from app.services.jobs.handlers import JobHandlers

        handlers = JobHandlers(db, None, mock.Mock())
        service = mock.Mock()
        service.lock_keys.return_value = keys
        ctx = mock.Mock(spec=JobContext, registry_id="r1")
        ctx.body = {"stage": "test", "dry_run": False}
        handlers.context = mock.Mock(return_value=ctx)
        handlers._host_credentials = mock.Mock(return_value=None)
        handlers._deploy_service = mock.Mock(return_value=service)
        handlers._frozen = mock.Mock()
        handlers._held = mock.Mock(side_effect=lambda ctx, payload, request: request)
        handlers._deploy = mock.Mock(return_value=[{"ok": True}])

        return handlers

    def test_a_target_names_no_stack_by_default(self):
        from pathlib import Path

        from action_platform.abc.deploy_target import DeployTarget
        from action_platform.core.context import Context

        class Plain(DeployTarget):
            name = "plain"

            def preflight(self, ctx):
                return None

            def deploy(self, ctx):
                return None

        self.assertIsNone(Plain().lock_key(Context(repo_root=Path("."), stage="test")))

    def test_the_service_keys_are_the_stacks_its_targets_name(self):
        import tempfile
        from contextlib import contextmanager
        from pathlib import Path

        from action_platform.core.exception import DeployError
        from action_platform.core.release.deploy import Deployer
        from app.schemas import DeployRequest
        from app.services.deployments.service import DeploymentsService

        shipped = tempfile.TemporaryDirectory()
        self.addCleanup(shipped.cleanup)
        view = mock.Mock()
        view.materialize.return_value = Path(shipped.name)
        state = {"open": False}
        seen = []

        def named_key(ctx):
            seen.append((state["open"], ctx.stage, ctx.files, Path(ctx.repo_root)))

            return "shared-stack"

        named, plain = mock.Mock(), mock.Mock()
        named.lock_key.side_effect = named_key
        plain.lock_key.return_value = None
        deployer = Deployer(mock.Mock(), Path(shipped.name), files=view)
        deployer.targets = mock.Mock(return_value=[named, plain])
        tool = mock.Mock(deployer=deployer)

        @contextmanager
        def shipping(id, version):
            state["open"] = True

            try:
                yield tool
            finally:
                state["open"] = False

        service = DeploymentsService(mock.Mock())
        service._shipping = shipping
        body = DeployRequest(stage="test", dry_run=False)

        self.assertEqual(service.lock_keys("r1", body), ["shared-stack"])
        self.assertEqual(seen, [(True, "test", view, Path(shipped.name))])

        deployer.targets.side_effect = DeployError("no target")

        self.assertEqual(service.lock_keys("r1", body), [])

    def test_a_deploy_of_a_held_stack_is_busy_and_ships_nothing(self):
        from app.services.jobs.locks import Busy, JobLocks

        db = self.database()
        handlers = self.handlers(db, ["shared-stack"])

        with JobLocks(db).hold(["stack:shared-stack"]), self.assertRaises(Busy):
            handlers.deploy({})

        handlers._deploy.assert_not_called()

        self.assertEqual(handlers.deploy({}), [{"ok": True}])

    def test_a_deploy_without_a_stack_holds_no_more_than_before(self):
        from app.services.jobs.locks import JobLocks

        db = self.database()
        handlers = self.handlers(db, [])

        with JobLocks(db).hold(["stack:shared-stack"]):
            self.assertEqual(handlers.deploy({}), [{"ok": True}])

    def test_a_deploy_waiting_on_a_stack_is_deferred_and_says_why(self):
        from app.services.jobs.locks import JobLocks
        from app.services.jobs.worker import Worker

        db = self.database()
        queue = self.queue(db)
        job = queue.enqueue(
            Kind.DEPLOY, {"body": {"stage": "test"}}, organization_id="o1", app_id="a2"
        )
        handlers = self.handlers(db, ["shared-stack"])
        worker = Worker(db, None, "w", registry=mock.Mock())
        worker.handlers = {"deploy": handlers.deploy}

        with JobLocks(db).hold(["stack:shared-stack"]):
            worker.handle(queue.claim("w"))

        found = queue.get(job.id)

        self.assertEqual(found.status, "queued")
        self.assertIn(
            "the deploy lock of stack shared-stack is held", queue.waiting(found)
        )
        handlers._deploy.assert_not_called()
