from __future__ import annotations

from unittest import mock

from action_platform.testing.fixtures import TempCase
from tests.support import migrated_url


class EnqueueRaceTest(TempCase):
    def setUp(self) -> None:
        super().setUp()
        from app.core.db import Database
        from app.services.jobs import JobQueue

        self.database = Database(migrated_url(self.tmp_path / "jobs.db"))
        self.addCleanup(self.database.dispose)
        self.queue = JobQueue(self.database)

    def test_losing_the_race_joins_the_job_the_other_caller_queued(self) -> None:
        from app.repositories.jobs import JobStore
        from app.services.jobs.kinds import Kind

        first = self.queue.enqueue(Kind.SYNC, {}, app_id="a1", dedupe_key="sync")
        real = JobStore.deduped
        calls = []

        def blind_once(store, *args, **kwargs):
            calls.append(args)

            if len(calls) <= 2:
                return []

            return real(store, *args, **kwargs)

        with mock.patch.object(JobStore, "deduped", blind_once):
            second = self.queue.enqueue(Kind.SYNC, {}, app_id="a1", dedupe_key="sync")

        self.assertEqual(second.id, first.id)

    def test_an_error_without_a_dedupe_key_is_not_swallowed(self) -> None:
        from app.repositories.jobs import DuplicateJob
        from app.services.jobs.kinds import Kind

        failure = DuplicateJob()

        with (
            mock.patch.object(self.queue, "_enqueue", side_effect=failure),
            self.assertRaises(DuplicateJob),
        ):
            self.queue.enqueue(Kind.SYNC, {})

    def test_ensure_losing_the_race_joins_the_job_the_other_caller_queued(self) -> None:
        from app.repositories.jobs import JobStore
        from app.services.jobs.kinds import Kind

        first = self.queue.ensure(
            Kind.SECURITY_SCAN, {}, dedupe_key=Kind.SECURITY_SCAN, app_id="a1"
        )
        real = JobStore.deduped
        calls = []

        def blind_once(store, *args, **kwargs):
            calls.append(args)

            if len(calls) <= 2:
                return []

            return real(store, *args, **kwargs)

        with mock.patch.object(JobStore, "deduped", blind_once):
            second = self.queue.ensure(
                Kind.SECURITY_SCAN, {}, dedupe_key=Kind.SECURITY_SCAN, app_id="a1"
            )

        self.assertEqual(second.id, first.id)

    def test_ensure_deploy_step_race_joins_the_queued_step(self) -> None:
        from app.repositories.jobs import JobStore
        from app.services.jobs.kinds import Kind

        key = f"{Kind.DEPLOY_STEP}:d1"
        first = self.queue.ensure(Kind.DEPLOY_STEP, {}, dedupe_key=key, app_id="a1")
        real = JobStore.deduped
        calls = []

        def blind_once(store, *args, **kwargs):
            calls.append(args)

            if len(calls) <= 2:
                return []

            return real(store, *args, **kwargs)

        with mock.patch.object(JobStore, "deduped", blind_once):
            second = self.queue.ensure(
                Kind.DEPLOY_STEP, {}, dedupe_key=key, app_id="a1"
            )

        self.assertEqual(second.id, first.id)
