from datetime import timedelta

from sqlalchemy import select

from tests.test_access import GateCase

DAYS = 30


class RetentionSweepTest(GateCase):
    def setUp(self):
        super().setUp()
        self.register()

    def seed(self) -> None:
        from app.core.db.models import Deployment, HostResponse, Job, JobLog
        from app.core.shared.clock import now
        from app.modules.events.models import PlatformEvent

        old = now() - timedelta(days=DAYS + 1)
        recent = now() - timedelta(days=DAYS - 1)

        with self.app.state.db.session() as s:
            for id, status, created in (
                ("old-done", "done", old),
                ("old-deployed", "done", old),
                ("old-failed", "failed", old),
                ("recent-done", "done", recent),
            ):
                s.add(
                    Job(
                        id=id,
                        kind="deploy",
                        status=status,
                        payload="{}",
                        created_at=created,
                    )
                )
                s.add(JobLog(job_id=id, seq=0, line=f"{id} ran", at=created))

            s.add(
                Deployment(
                    id="d1",
                    app_id="a1",
                    target="web",
                    kind="lambda",
                    stage="production",
                    version="1.0.0",
                    status="success",
                    executor="platform",
                    external_ref="d1",
                    job_id="old-deployed",
                )
            )
            s.add(HostResponse(app_id="a1", key="old", body="{}", stored_at=old))
            s.add(HostResponse(app_id="a1", key="recent", body="{}", stored_at=recent))

            for subject, created in (("old", old), ("recent", recent)):
                s.add(
                    PlatformEvent(
                        organization_id=self.org["id"],
                        kind="session.created",
                        subject_id=subject,
                        created_at=created,
                    )
                )

    def sweep(self) -> dict[str, int]:
        from app.services.jobs import JobQueue
        from app.services.jobs.retention import RetentionSweep

        db = self.app.state.db

        return RetentionSweep(db, JobQueue(db), DAYS, DAYS).run()

    def test_old_done_jobs_and_their_logs_go(self):
        from app.core.db.models import HostResponse, Job, JobLog
        from app.modules.events.models import PlatformEvent

        self.seed()

        done = self.sweep()

        with self.app.state.db.session() as s:
            jobs = set(s.scalars(select(Job.id).where(Job.kind == "deploy")))
            logs = set(s.scalars(select(JobLog.job_id)))
            answers = set(s.scalars(select(HostResponse.key)))
            events = set(
                s.scalars(
                    select(PlatformEvent.subject_id).where(
                        PlatformEvent.kind == "session.created"
                    )
                )
            )

        self.assertEqual(
            done,
            {
                "jobs": 1,
                "job_log": 1,
                "host_responses": 1,
                "platform_events": 1,
                "agent_sessions_expired": 0,
            },
        )
        self.assertEqual(jobs, {"old-deployed", "old-failed", "recent-done"})
        self.assertEqual(logs, jobs)
        self.assertEqual(answers, {"recent"})
        self.assertEqual(events, {"recent"})

    def test_the_sweep_queues_its_next_round_once(self):
        from app.core.db.models import Job
        from app.services.jobs.kinds import Kind

        self.sweep()
        self.sweep()

        with self.app.state.db.session() as s:
            queued = list(
                s.scalars(
                    select(Job).where(
                        Job.kind == Kind.RETENTION_SWEEP, Job.status == "queued"
                    )
                )
            )

        self.assertEqual(len(queued), 1)
        self.assertGreater(
            queued[0].run_after, queued[0].created_at + timedelta(hours=23)
        )
