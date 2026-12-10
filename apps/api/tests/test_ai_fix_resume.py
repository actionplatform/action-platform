"""Fix with AI in CI mode after the draft: the sweep and a CI webhook queue a check, the check reads the pull request's CI — green marks it ready for review, nothing reported in time leaves it unverified, red queues an attempt that commits on the same branch — and after three attempts the run fails with the draft kept. It never merges."""

from __future__ import annotations

import json
from datetime import timedelta
from unittest import mock

from action_platform.abc.ci_runner import Check, LogChunk
from action_platform.core.context import ChangeText, PullRequestState
from action_platform.providers.ai import FakeProvider
from tests.test_ai_fix_ci import CiModeCase, CodeHost


class ReviewedHost(CodeHost):
    """The code host once the draft is open: its CI on the head, the draft flag, the body."""

    def __init__(self, files: dict[str, str]) -> None:
        super().__init__(files)
        self.checks: str | None = None
        self.state = "open"
        self.readied: list[int] = []
        self.bodies: dict[int, str] = {}
        self.merged: list[int] = []

    def open_pr(self, ctx, base, head, title, body, draft=False):
        ref = super().open_pr(ctx, base, head, title, body, draft)
        self.bodies[ref.number] = body
        self.head = head

        return ref

    def pull_request(self, repo: str, number: int) -> PullRequestState:
        sha = f"sha{len(self.trees) - 1}"

        return PullRequestState(
            number=number,
            url=f"https://github.com/acme/demo/pull/{number}",
            head=self.head,
            base="main",
            sha=sha,
            state=self.state,
            draft=number not in self.readied,
            checks=self.checks,
            reviews=None,
        )

    def merge_pull_request(self, repo, number, method, sha):
        self.merged.append(number)

    def mark_ready(self, repo: str, number: int) -> None:
        self.readied.append(number)

    def changed_files(self, repo: str, base: str, head: str) -> list[str]:
        return sorted(
            p for p, t in self.trees[head].items() if self.trees[base].get(p) != t
        )

    def open_pull_request_for(self, repo, head, base):
        return None

    def update_pull_request(self, repo: str, number: int, body: str) -> None:
        self.bodies[number] = body

    def change_request(self, repo: str, number: int) -> ChangeText:
        return ChangeText(number, "t", self.bodies[number], None)

    def issue(self, repo, number):
        return None

    def release_of(self, repo, tag):
        return None

    def update_release(self, repo, tag, body):
        return None


class Runner:
    name = "github_actions"

    def checks(self, ref: str) -> list[Check]:
        return [
            Check(name="test", status="failure", url="https://ci/1", run=7, job="71"),
            Check(name="lint", status="success"),
        ]

    def log_tail(self, job, number, node=None, limit=None) -> LogChunk:
        return LogChunk(
            text="FAILED tests/test_add.py::test_add - assert -1 == 3\nTOKEN=supersecretvalue1\n",
            next_start=0,
            more=False,
        )


class ResumeCase(CiModeCase):
    def setUp(self):
        super().setUp()
        self.code = ReviewedHost({**{k: v for k, v in self.code.trees["sha0"].items()}})
        runner = mock.patch(
            "app.services.ai_fix.resume.CiService.runner_for",
            return_value=Runner(),
        )
        runner.start()
        self.addCleanup(runner.stop)

    def aifix(self, fake: FakeProvider | None = None):
        from app.repositories.workspace.source import get_registry
        from app.services.ai_fix import AiFix
        from app.services.jobs import JobQueue

        return AiFix(
            self.app.state.db,
            self.app.state.sealer,
            get_registry(),
            provider=fake,
            public_url="https://ap.example",
            hosts=lambda credentials, repo: self.code,
            queue=JobQueue(self.app.state.db),
        )

    def check(self) -> dict:
        from app.repositories.ai_fix import AiFixRuns
        from app.services.ai_fix.resume import check_payload

        with self.app.state.db.session() as s:
            payload = check_payload(AiFixRuns(s).get(self.job_id))

        return self.aifix().run("check-job", payload)

    def attempt_job(self):
        from sqlalchemy import select

        from app.core.db.models import Job

        with self.app.state.db.session() as s:
            return s.scalars(
                select(Job).where(Job.dedupe_key == f"attempt:{self.job_id}")
            ).first()

    def run_attempt(self, fake: FakeProvider) -> dict:
        job = self.attempt_job()

        return self.aifix(fake).run(job.id, json.loads(job.payload))

    def waited(self, minutes: int) -> None:
        from app.core.db.models import AiFixRun
        from app.core.shared.clock import now

        with self.app.state.db.session() as s:
            s.get(AiFixRun, self.job_id).waiting_since = now() - timedelta(
                minutes=minutes
            )

    @staticmethod
    def repairing(n: int = 0) -> FakeProvider:
        fake = FakeProvider()
        fake.steps = [
            fake.call("read_file", path="src.js"),
            fake.call(
                "write_file",
                path="src.js",
                content=f"module.exports = (a, b) => a + b + {n}\n",
            ),
            fake.call("finish", summary="kept the sum, satisfied the test"),
        ]

        return fake


class CheckTest(ResumeCase):
    def test_green_marks_the_draft_ready_for_review_and_never_merges(self):
        self.fix_ci(self.fixing())
        self.code.checks = "success"

        result = self.check()

        self.assertEqual(result["status"], "ready", result)
        self.assertEqual(self.code.readied, [90])
        self.assertEqual(self.code.merged, [])
        view = self.run_view()
        self.assertEqual(view["status"], "ready")
        self.assertEqual(view["events"][-1]["step"], "ready")
        self.assertIn("ready for review", view["reason"])

    def test_running_ci_keeps_the_run_waiting(self):
        from app.core.db.models import AiFixRun

        self.fix_ci(self.fixing())
        self.code.checks = "pending"

        with self.app.state.db.session() as s:
            s.get(AiFixRun, self.job_id).next_check_at = None

        self.assertEqual(self.check()["status"], "waiting_ci")

        with self.app.state.db.session() as s:
            self.assertIsNotNone(s.get(AiFixRun, self.job_id).next_check_at)

        self.assertEqual(self.run_view()["status"], "waiting_ci")

    def test_no_check_within_the_wait_leaves_it_unverified_and_says_so(self):
        self.fix_ci(self.fixing())
        self.waited(5)
        self.assertEqual(self.check()["status"], "waiting_ci")

        self.waited(16)
        result = self.check()

        self.assertEqual(result["status"], "unverified")
        self.assertIn("## Summary", self.code.bodies[90])
        self.assertIn("**Not tested:**", self.code.bodies[90])
        self.assertEqual(self.code.readied, [])
        self.assertEqual(self.run_view()["status"], "unverified")

    def test_ci_that_never_finishes_fails_the_run(self):
        self.fix_ci(self.fixing())
        self.code.checks = "pending"
        self.waited(7 * 60)

        result = self.check()

        self.assertEqual(result["status"], "failed")
        self.assertIn("did not finish", result["reason"])

    def test_a_merged_pull_request_ends_the_run_ready(self):
        self.fix_ci(self.fixing())
        self.code.state = "merged"

        self.assertEqual(self.check()["status"], "ready")

    def test_a_closed_pull_request_fails_the_run(self):
        self.fix_ci(self.fixing())
        self.code.state = "closed"

        self.assertEqual(self.check()["status"], "failed")

    def test_a_run_that_no_longer_waits_is_skipped(self):
        self.fix_ci(self.fixing())
        self.client.post(
            f"/api/v1/projects/p1/apps/a1/ai-fix/{self.job_id}/cancel", headers=self.h()
        )
        self.code.checks = "success"

        self.assertEqual(self.check()["status"], "skipped")
        self.assertEqual(self.code.readied, [])


class AttemptTest(ResumeCase):
    def test_red_queues_an_attempt_that_commits_on_the_same_branch(self):
        self.fix_ci(self.fixing())
        self.code.checks = "failure"

        result = self.check()

        self.assertEqual((result["status"], result["attempt"]), ("attempt", 2))
        view = self.run_view()
        self.assertEqual((view["status"], view["attempt"]), ("running", 2))
        self.assertEqual(view["events"][-1]["step"], "attempt")

        fake = self.repairing()
        done = self.run_attempt(fake)

        self.assertEqual(done["status"], "waiting_ci", done)
        commit = self.code.commits[-1]
        self.assertEqual(
            (commit["branch"], commit["parent"], commit["create"]),
            ("bugfix/12-ai-security", "sha1", False),
        )
        self.assertEqual(
            commit["message"], "fix: make CI pass, attempt 2 of Fix with AI (#12)"
        )
        brief = fake.conversations[0][1].content
        self.assertIn("Attempt 2 of 3", brief)
        self.assertIn("FAILED tests/test_add.py::test_add", brief)
        self.assertNotIn("supersecretvalue1", brief)
        self.assertIn("- test: https://ci/1", brief)
        self.assertIn("+module.exports = (a, b) => a + b", brief)
        self.assertIn("Fix the security vulnerabilities", brief)
        view = self.run_view()
        self.assertEqual((view["status"], view["head_sha"]), ("waiting_ci", "sha2"))
        self.assertEqual(view["steps"], 6)

    def test_three_red_attempts_fail_the_run_and_keep_the_draft(self):
        self.fix_ci(self.fixing())
        self.code.checks = "failure"

        for n in range(2):
            self.assertEqual(self.check()["status"], "attempt")
            self.assertEqual(
                self.run_attempt(self.repairing(n))["status"], "waiting_ci", n
            )
            self.mark_attempt_done()

        result = self.check()

        self.assertEqual(result["status"], "failed")
        self.assertIn("after 3 attempts", result["reason"])
        self.assertEqual(self.code.readied, [])
        self.assertEqual(self.run_view()["attempt"], 3)

    def test_an_attempt_that_changes_nothing_fails_the_run(self):
        self.fix_ci(self.fixing())
        self.code.checks = "failure"
        self.check()
        fake = FakeProvider()
        fake.steps = [fake.call("finish", summary="cannot")]

        done = self.run_attempt(fake)

        self.assertEqual(done["status"], "failed")
        self.assertIn("changed nothing", done["reason"])

    def mark_attempt_done(self) -> None:
        from app.core.db.models import Job

        job = self.attempt_job()

        with self.app.state.db.session() as s:
            s.get(Job, job.id).status = "done"


class WatchTest(ResumeCase):
    def checks_queued(self) -> list:
        from sqlalchemy import select

        from app.core.db.models import Job

        with self.app.state.db.session() as s:
            return list(
                s.scalars(
                    select(Job).where(
                        Job.dedupe_key == f"check:{self.job_id}",
                        Job.status == "queued",
                    )
                )
            )

    def test_the_sweep_queues_one_check_of_each_due_run(self):
        from app.core.db.models import AiFixRun
        from app.core.shared.clock import now
        from app.services.ai_fix.watch import AiFixWatch
        from app.services.jobs import JobQueue

        self.fix_ci(self.fixing())
        watch = AiFixWatch(self.app.state.db, JobQueue(self.app.state.db))

        self.assertEqual(watch.sweep(), 0)

        with self.app.state.db.session() as s:
            s.get(AiFixRun, self.job_id).next_check_at = now() - timedelta(seconds=1)

        watch.sweep()
        watch.sweep()

        self.assertEqual(len(self.checks_queued()), 1)

    def test_the_sync_sweep_job_also_sweeps_the_runs(self):
        from app.services.jobs.handlers import JobHandlers

        handlers = mock.Mock(database=self.app.state.db)

        with mock.patch(
            "app.services.jobs.handlers.SyncSweep.run", return_value={"apps": 0}
        ):
            done = JobHandlers.sync_sweep(handlers, {})

        self.assertEqual(
            done,
            {
                "apps": 0,
                "ai_fix_checks": 0,
                "change_run_checks": 0,
                "back_merge_checks": 0,
                "deployment_checks": 0,
            },
        )

    def test_a_ci_webhook_checks_the_app_at_once(self):
        from app.repositories.workspace.source import get_registry
        from app.services.integrations.webhooks import Delivery, Webhooks
        from app.services.jobs import JobQueue

        self.fix_ci(self.fixing())

        with self.app.state.db.session() as s:
            hooks = Webhooks(
                s,
                self.app.state.sealer,
                get_registry(),
                JobQueue(self.app.state.db),
            )

            with mock.patch.object(
                hooks, "_apps_for", return_value=[(mock.Mock(id="a1"), "o")]
            ):
                hooks._queue(
                    Delivery("github", "check_suite", "acme/demo", False), None
                )

        self.assertEqual(len(self.checks_queued()), 1)

    def test_other_events_do_not_check(self):
        from app.services.ai_fix.watch import AiFixWatch
        from app.services.jobs import JobQueue

        self.fix_ci(self.fixing())

        self.assertEqual(
            AiFixWatch(self.app.state.db, JobQueue(self.app.state.db)).delivered(
                "push", ["a1"]
            ),
            0,
        )
