"""A worker that dies while following a dispatched deploy: the job is reaped, a new worker follows the stored run to its result, and the deployment row ends with it."""

from __future__ import annotations

import contextlib
import threading
from datetime import datetime, timedelta, timezone

from action_platform.abc.ci_runner import CIRunner
from action_platform.core.config import Config
from action_platform.core.context import Context, Run, RunRef
from action_platform.runtime import dispatch
from action_platform.testing.fixtures import TempCase
from app.services.jobs.kinds import Kind
from tests.support import migrated_url

RUN_URL = "https://jenkins.acme.io/job/api/job/api-prod/24/"


class Jenkins(CIRunner):
    name = "jenkins"

    def __init__(self, statuses):
        self.statuses = list(statuses)
        self.started = []
        self.asked = []

    def test(self):
        return None

    def start(self, job, ref, params=None):
        self.started.append((job, ref, params))

        return RunRef(id="queue:9")

    def run_of(self, job, ref):
        if not ref.id.startswith("queue:"):
            raise NotImplementedError

        return self._run()

    def run(self, job, number):
        self.asked.append(number)

        return self._run()

    def _run(self):
        status = self.statuses.pop(0) if len(self.statuses) > 1 else self.statuses[0]

        return Run(number=24, status=status, url=RUN_URL)


def target(runner):
    config = Config.from_dict(
        {
            "project": {"name": "api"},
            "deploy": {
                "targets": [
                    {
                        "name": "dokploy-prod",
                        "kind": "pypi",
                        "package": "api",
                        "run_by": "jenkins",
                        "observe": False,
                        "job": "api/api-prod",
                        "version_parameter": "TAG",
                        "stages": ["prod"],
                    }
                ]
            },
        }
    )
    config.ci = [runner]

    return config.dispatched()[0]


def context(root):
    return Context(repo_root=root, next_version="0.69.1", stage="prod", tag="v0.69.1")


class ResumeTest(TempCase):
    def setUp(self):
        super().setUp()
        from app.core.db import Database
        from app.core.db.models import App, Deployment, Organization, Project
        from app.core.shared.clock import now
        from app.services.jobs import JobQueue

        self.db = Database(migrated_url(self.tmp_path / "q.db"))
        self.queue = JobQueue(self.db)

        with self.db.session() as s:
            s.add(Organization(id="o1", name="Acme", slug="acme"))
            s.add(Project(id="p1", organization_id="o1", name="Api", slug="api"))
            s.add(App(id="a1", project_id="p1", registry_id="r1", name="api"))

        self.job = self.queue.enqueue(
            Kind.DEPLOY, {"body": {"stage": "prod", "version": "0.69.1"}}, app_id="a1"
        )

        with self.db.session() as s:
            s.add(
                Deployment(
                    id="d1",
                    app_id="a1",
                    target="dokploy-prod",
                    kind="pypi",
                    stage="prod",
                    version="0.69.1",
                    status="running",
                    executor="platform",
                    external_ref=self.job.id,
                    job_id=self.job.id,
                    started_at=now(),
                )
            )

    def journal(self, stopping=None):
        from app.services.jobs.journal import JobJournal

        return JobJournal(self.db, self.job.id, stopping)

    def deployment(self):
        from app.core.db.models import Deployment

        with self.db.session() as s:
            return s.get(Deployment, "d1")

    def lose_worker(self, name="w1"):
        from app.core.db.models import Job, Worker
        from app.core.shared.clock import now

        with self.db.session() as s:
            s.add(
                Worker(
                    name=name,
                    kinds="deploy",
                    host="h",
                    started_at=now() - timedelta(hours=1),
                    last_seen=now() - timedelta(minutes=10),
                )
            )
            s.query(Job).filter(Job.id == self.job.id).update({"locked_by": name})

    def test_a_new_worker_follows_the_stored_run_and_records_its_failure(self):
        self.queue.claim("w1")
        first = Jenkins(["running"])
        stopping = threading.Event()

        class Dies(Exception):
            pass

        def wait(seconds):
            raise Dies

        journal = self.journal(stopping)
        journal.wait = wait

        with dispatch.journal(journal), contextlib.suppress(Dies):
            target(first).deploy(context(self.tmp_path))

        self.assertEqual(len(first.started), 1)
        self.assertEqual(self.deployment().url, RUN_URL)
        self.lose_worker()

        self.assertEqual(self.queue.reap(), 1)
        self.assertEqual(self.queue.get(self.job.id).status, "queued")

        claimed = self.queue.claim("w2")
        self.assertEqual(claimed.attempts, 1)
        second = Jenkins(["failure"])

        with dispatch.journal(self.journal()):
            result = target(second).deploy(context(self.tmp_path))

        self.assertEqual(second.started, [])
        self.assertEqual(second.asked, [24])
        self.assertFalse(result.ok)
        self.assertEqual(result.url, RUN_URL)
        self.assertEqual(result.error, "jenkins run ended failure")

    def test_a_resumed_run_that_succeeded_is_a_success(self):
        self.journal().started(
            "dokploy-prod",
            {
                "runner": "jenkins",
                "job": "api/api-prod",
                "ref": "queue:9",
                "url": RUN_URL,
                "tag": "v0.69.1",
                "since": datetime.now(timezone.utc).isoformat(),
                "number": 24,
            },
        )
        runner = Jenkins(["success"])

        with dispatch.journal(self.journal()):
            result = target(runner).deploy(context(self.tmp_path))

        self.assertEqual(runner.started, [])
        self.assertTrue(result.ok)
        self.assertEqual(result.url, RUN_URL)

    def test_a_deploy_lost_before_its_run_was_known_fails_with_its_deployment(self):
        from app.services.jobs.queue import REDEPLOY

        self.queue.claim("w1")
        self.lose_worker()

        self.assertEqual(self.queue.reap(), 1)

        job = self.queue.get(self.job.id)
        row = self.deployment()
        self.assertEqual((job.status, job.error), ("failed", REDEPLOY))
        self.assertEqual((row.status, row.error), ("failure", REDEPLOY))
        self.assertIsNotNone(row.finished_at)

    def test_a_job_that_fails_for_good_fails_its_deployment(self):
        self.queue.claim("w1")
        self.queue.fail(self.job.id, "the target said no", retry=False)

        row = self.deployment()
        self.assertEqual((row.status, row.error), ("failure", "the target said no"))
        self.assertIsNotNone(row.finished_at)

    def test_a_deployment_left_running_by_a_failed_job_is_settled(self):
        from app.core.db.models import Job

        with self.db.session() as s:
            s.query(Job).filter(Job.id == self.job.id).update(
                {"status": "failed", "error": "worker lost"}
            )

        self.assertEqual(self.queue.settle(), 1)

        row = self.deployment()
        self.assertEqual((row.status, row.error), ("failure", "worker lost"))
        self.assertIsNotNone(row.finished_at)
        self.assertEqual(self.queue.settle(), 0)

    def test_the_reaper_settles_on_its_first_pass(self):
        from app.core.db.models import Job

        with self.db.session() as s:
            s.query(Job).filter(Job.id == self.job.id).update({"status": "failed"})

        self.assertEqual(self.queue.reap(), 0)
        self.assertEqual(self.deployment().status, "failure")

    def test_a_stopped_worker_claims_nothing(self):
        from unittest import mock

        from app.services.jobs.worker import Worker

        holder = mock.Mock()
        holder.queue = self.queue
        holder.stopping = threading.Event()
        holder.stopping.set()

        self.assertEqual(Worker._run_serial(holder, 0, False, ["deploy"]), 0)
        self.assertEqual(self.queue.get(self.job.id).status, "queued")

    def test_a_job_whose_lease_expired_is_requeued_and_one_out_of_attempts_fails(self):
        from app.core.db.models import Job
        from app.core.shared.clock import now
        from app.services.jobs.queue import MAX_ATTEMPTS, STALE_AFTER

        sync = self.queue.enqueue(Kind.SYNC, {}, app_id="a1")
        self.queue.claim("w1", ["sync"])

        with self.db.session() as s:
            s.query(Job).filter(Job.id == sync.id).update(
                {"locked_at": now() - STALE_AFTER - timedelta(seconds=1)}
            )

        self.assertEqual(self.queue.reap(), 1)
        self.assertEqual(self.queue.get(sync.id).status, "queued")

        self.queue.claim("w1", ["sync"])

        with self.db.session() as s:
            s.query(Job).filter(Job.id == sync.id).update(
                {"locked_at": now() - timedelta(hours=1), "attempts": MAX_ATTEMPTS}
            )

        self.assertEqual(self.queue.reap(), 1)
        self.assertEqual(
            (self.queue.get(sync.id).status, self.queue.get(sync.id).error),
            ("failed", "worker lost"),
        )

    def test_a_job_of_a_live_worker_is_not_reaped(self):
        from app.core.db.models import Worker
        from app.core.shared.clock import now

        with self.db.session() as s:
            s.add(
                Worker(
                    name="w1",
                    kinds="deploy",
                    host="h",
                    started_at=now(),
                    last_seen=now(),
                )
            )

        self.queue.claim("w1")

        self.assertEqual(self.queue.reap(), 0)

    def test_on_shutdown_a_followed_run_hands_the_job_back_resumable(self):
        from unittest import mock

        from app.services.jobs.worker import Worker

        claimed = self.queue.claim("w1")
        holder = mock.Mock()
        holder.name = "w1"
        holder.database = self.db
        holder.queue = self.queue
        holder.stopping = threading.Event()
        holder.stopping.set()
        holder.logs.record.return_value = mock.MagicMock()
        holder.holding.return_value = mock.MagicMock()
        runner = Jenkins(["running"])

        def handler(payload):
            return target(runner).deploy(context(self.tmp_path))

        Worker._run(holder, claimed, handler, {})

        job = self.queue.get(self.job.id)
        self.assertEqual((job.status, job.attempts, job.locked_by), ("queued", 0, None))
        self.assertEqual(self.deployment().status, "running")
        self.assertEqual(self.journal().known("dokploy-prod")["number"], 24)
