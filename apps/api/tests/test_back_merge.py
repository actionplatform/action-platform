"""Back-merge: a hotfix merged into main queues a job that opens `chore/sync-main-<ref>` into develop and merges it once its gates pass, checking again instead of waiting in a job; a conflict, a failed gate or manual mode leaves it pending with the reason; Sync develop opens it on demand; a release from develop behind main is refused, naming the open pull request."""

from __future__ import annotations

import unittest
from datetime import timedelta
from unittest import mock

from action_platform.core.context import (
    CommitRow,
    MergeRef,
    PRRef,
    PullRequestState,
)
from action_platform.core.flow.gitflow import Missing
from action_platform.core.flow.hosted.remote import RemoteRefs
from action_platform.core.flow.sync import Survey
from app.services.jobs.kinds import Kind
from tests.test_clone_free import (
    STAMP,
    CloneFreeCase,
    CloneFreeReleaseTest,
    HostRepository,
)

try:
    from fastapi.testclient import TestClient
except ImportError:
    TestClient = None

HOTFIX = CommitRow(
    sha="h1abcdef", subject="fix(auth): expiry", author="Ada", date=STAMP
)


class SyncingHost(HostRepository):
    """A repository with main and develop, main one hotfix ahead: it merges pull requests, starts branches and opens pull requests."""

    def __init__(self) -> None:
        super().__init__()
        self.refs = RemoteRefs(
            branches={
                "main": "m1abcdef",
                "develop": "d1abcdef",
                "hotfix/9-expiry": "h1abcdef",
            },
            tags={"v1.0.0": "t1abcdef"},
            default_branch="main",
        )
        self.behind = [HOTFIX]
        self.created: list[tuple[str, str]] = []
        self.prs: list[dict] = []
        self.merged: list[tuple] = []
        self.states: dict[int, PullRequestState] = {
            9: self.state(9, "hotfix/9-expiry", "main", "h1abcdef")
        }
        self.refuse: str | None = None

    @staticmethod
    def state(number, head, base, sha, checks="success", state="open"):
        return PullRequestState(
            number=number,
            url=f"https://github.com/acme/demo/pull/{number}",
            head=head,
            base=base,
            sha=sha,
            state=state,
            draft=False,
            checks=checks,
            reviews=None,
        )

    def compare(self, repo, base, head):
        if (base, head) == ("develop", "main"):
            return list(self.behind)

        return [HOTFIX]

    def create_branch(self, branch, sha):
        self.created.append((branch, sha))

        return True

    def open_pr(self, ctx, base, head, title, body, draft=False):
        number = 20 + len(self.prs)
        self.prs.append({"base": base, "head": head, "title": title, "body": body})
        self.states[number] = self.state(number, head, base, self.refs.branches["main"])

        return PRRef(number=number, url=f"https://github.com/acme/demo/pull/{number}")

    def pull_request(self, repo, number):
        return self.states[number]

    def merge_pull_request(self, repo, number, method, sha):
        if number == 9:
            return MergeRef(number=number, sha="merge9")

        if self.refuse:
            from action_platform.core.exception import ProviderError

            raise ProviderError(self.refuse)

        self.merged.append((number, method, sha))

        return MergeRef(number=number, sha=f"merge{number}")


@unittest.skipUnless(TestClient, "fastapi is not installed")
class BackMergeCase(CloneFreeCase):
    def setUp(self):
        super().setUp()
        self.host = SyncingHost()

    def patches(self) -> list:
        return super().patches() + [
            mock.patch(
                "app.services.activity.merge.build_source_host",
                side_effect=lambda *a, **k: self.host,
            ),
            mock.patch(
                "app.services.activity.back_merge.build_source_host",
                side_effect=lambda *a, **k: self.host,
            ),
        ]

    def work(self, kind: str) -> None:
        from app.services.jobs.worker import Worker

        Worker(self.app.state.db, self.app.state.secrets, "test").run(
            once=True, kinds=[kind]
        )

    def jobs(self, kind: str) -> list:
        from sqlalchemy import select

        from app.core.db.models import Job

        with self.app.state.db.session() as s:
            return list(s.scalars(select(Job).where(Job.kind == kind)))

    def service(self):
        from app.services.activity.back_merge import BackMergeService
        from app.services.jobs import JobQueue

        return BackMergeService(
            self.app.state.db,
            self.app.state.sealer,
            self.registry,
            JobQueue(self.app.state.db),
        )

    def row(self):
        from app.repositories.activity import BackMerges

        with self.app.state.db.session() as s:
            row = BackMerges(s).latest("a1")
            s.expunge(row)

            return row

    def merge_hotfix(self) -> None:
        res = self.client.post(
            "/api/v1/projects/-/apps/a1/merge",
            json={"number": 9, "dry_run": False},
            headers=self.h(),
        )
        self.assertEqual(res.status_code, 202, res.text)
        self.work(Kind.MERGE)

    def opened(self):
        self.merge_hotfix()
        self.work(Kind.BACK_MERGE)

        return self.row()

    def configure(self, **project) -> None:
        from app.repositories.configuration.config_store import ConfigStore

        ConfigStore(self.app.state.db).set(
            self.registry_id,
            {
                "source_host": {"kind": "github", "repo": "acme/demo"},
                "project": project,
            },
        )


class AfterMergeTest(BackMergeCase):
    def test_a_hotfix_merged_into_main_opens_the_sync_pull_request_into_develop(self):
        row = self.opened()

        self.assertEqual(self.host.created, [("chore/sync-main-merge9", "m1abcdef")])
        self.assertEqual(
            (self.host.prs[0]["base"], self.host.prs[0]["head"]),
            ("develop", "chore/sync-main-merge9"),
        )
        self.assertIn("fix(auth): expiry", self.host.prs[0]["body"])
        self.assertEqual(
            (row.status, row.pr_number, row.trigger), ("waiting", 20, "merge #9")
        )

    def test_green_ci_merges_it_with_a_merge_commit(self):
        row = self.opened()

        done = self.service().check(row.id)

        self.assertEqual(done["status"], "merged", done)
        self.assertEqual(self.host.merged, [(20, "merge", "m1abcdef")])
        self.assertEqual(self.row().merge_sha, "merge20")

    def test_running_ci_waits_without_holding_a_job(self):
        row = self.opened()
        self.host.states[20] = self.host.state(
            20, row.branch, "develop", "m1abcdef", checks="pending"
        )

        done = self.service().check(row.id)

        self.assertEqual(done["status"], "waiting")
        self.assertEqual(self.host.merged, [])
        self.assertEqual([j.status for j in self.jobs(Kind.BACK_MERGE)], ["done"])

    def test_the_sweep_queues_a_check_once_its_turn_came(self):
        from app.core.shared.clock import now
        from app.repositories.activity import BackMerges
        from app.services.activity.back_merge import BackMergeWatch
        from app.services.jobs import JobQueue

        row = self.opened()

        with self.app.state.db.session() as s:
            BackMerges(s).change(row.id, next_check_at=now() - timedelta(seconds=1))
            s.commit()

        self.assertEqual(
            BackMergeWatch(self.app.state.db, JobQueue(self.app.state.db)).sweep(), 1
        )
        self.work(Kind.BACK_MERGE)

        self.assertEqual(self.row().status, "merged")

    def test_an_app_without_ci_merges_with_no_check_reported(self):
        row = self.opened()
        self.configure(ci="none")
        self.host.states[20] = self.host.state(
            20, row.branch, "develop", "m1abcdef", checks=None
        )

        self.assertEqual(self.service().check(row.id)["status"], "merged")

    def test_an_app_with_ci_waits_for_a_check_to_report(self):
        row = self.opened()
        self.configure(ci="github")
        self.host.states[20] = self.host.state(
            20, row.branch, "develop", "m1abcdef", checks=None
        )

        self.assertEqual(self.service().check(row.id)["status"], "waiting")
        self.assertEqual(self.host.merged, [])

    def test_failed_ci_leaves_it_open_and_pending_with_the_reason(self):
        row = self.opened()
        self.host.states[20] = self.host.state(
            20, row.branch, "develop", "m1abcdef", checks="failure"
        )

        done = self.service().check(row.id)

        self.assertEqual(done["status"], "pending")
        self.assertIn("CI failed on m1abcdef", self.row().reason)
        self.assertEqual(self.host.merged, [])

    def test_a_merge_the_host_refuses_stays_pending(self):
        row = self.opened()
        self.host.refuse = "405: Pull Request is not mergeable"

        self.service().check(row.id)

        self.assertEqual(self.row().status, "pending")
        self.assertIn("not mergeable", self.row().reason)

    def test_a_pull_request_merged_on_the_host_ends_it(self):
        row = self.opened()
        self.host.states[20] = self.host.state(
            20, row.branch, "develop", "m1abcdef", state="merged"
        )

        self.assertEqual(self.service().check(row.id)["status"], "merged")
        self.assertEqual(self.host.merged, [])

    def test_a_merge_into_develop_queues_nothing(self):
        self.host.states[9] = self.host.state(9, "feature/9-x", "develop", "f1abcdef")
        self.merge_hotfix()

        self.assertEqual(self.jobs(Kind.BACK_MERGE), [])

    def test_a_develop_that_holds_main_opens_nothing(self):
        self.host.behind = []
        self.merge_hotfix()
        self.work(Kind.BACK_MERGE)

        self.assertEqual(self.host.prs, [])
        self.assertEqual(self.jobs(Kind.BACK_MERGE)[0].status, "done")

    def test_a_repository_without_develop_opens_nothing(self):
        del self.host.refs.branches["develop"]
        self.merge_hotfix()
        self.work(Kind.BACK_MERGE)

        self.assertEqual(self.host.prs, [])


class ConflictTest(BackMergeCase):
    def test_a_conflict_opens_the_pull_request_and_stays_pending(self):
        found = Survey([Missing("h1abcdef", "fix(auth): expiry")], ["a.txt"])

        with mock.patch("app.services.activity.back_merge.survey", return_value=found):
            row = self.opened()

        self.assertEqual(row.status, "pending")
        self.assertTrue(row.reason.startswith("conflict on a.txt"))
        self.assertIn("Conflicts on: a.txt", self.host.prs[0]["body"])

        self.service().check(row.id)

        self.assertEqual(self.row().status, "pending")
        self.assertEqual(self.host.merged, [])

    def test_once_the_conflict_is_resolved_on_the_branch_it_merges(self):
        found = Survey([Missing("h1abcdef", "fix(auth): expiry")], ["a.txt"])

        with mock.patch("app.services.activity.back_merge.survey", return_value=found):
            row = self.opened()

        self.host.states[20] = self.host.state(20, row.branch, "develop", "r1abcdef")

        self.assertEqual(self.service().check(row.id)["status"], "merged")


class ManualModeTest(BackMergeCase):
    def test_manual_mode_opens_the_pull_request_and_never_merges(self):
        res = self.client.put(
            "/api/v1/settings/back-merge", json={"mode": "manual"}, headers=self.h()
        )
        self.assertEqual(res.status_code, 200, res.text)
        self.assertEqual(
            self.client.get("/api/v1/settings/back-merge", headers=self.h()).json(),
            {"mode": "manual"},
        )

        row = self.opened()

        self.assertEqual((row.status, row.mode), ("pending", "manual"))
        self.assertEqual(row.reason, "manual mode: review and merge #20")
        self.service().check(row.id)
        self.assertEqual(self.host.merged, [])
        self.assertEqual(self.row().status, "pending")

    def test_the_mode_defaults_to_auto(self):
        self.assertEqual(
            self.client.get("/api/v1/settings/back-merge", headers=self.h()).json(),
            {"mode": "auto"},
        )


class SyncDevelopTest(BackMergeCase):
    def test_a_dry_run_lists_what_develop_lacks(self):
        res = self.client.post(
            "/api/v1/projects/p1/apps/a1/sync-develop", json={}, headers=self.h()
        )

        self.assertEqual(res.status_code, 200, res.text)
        body = res.json()
        self.assertEqual(
            (body["dry_run"], body["stable"], body["branch"]),
            (True, "main", "chore/sync-main-m1abcde"),
        )
        self.assertEqual([m["subject"] for m in body["behind"]], ["fix(auth): expiry"])
        self.assertEqual(self.host.prs, [])

    def test_sync_develop_queues_the_job_that_opens_it(self):
        res = self.client.post(
            "/api/v1/projects/p1/apps/a1/sync-develop",
            json={"dry_run": False},
            headers=self.h(),
        )

        self.assertEqual(res.status_code, 202, res.text)
        self.assertEqual(res.json()["poll"], f"/api/v1/jobs/{res.json()['job']}")
        self.work(Kind.BACK_MERGE)
        self.assertEqual(self.host.prs[0]["head"], "chore/sync-main-m1abcde")

        state = self.client.get(
            "/api/v1/projects/p1/apps/a1/back-merge", headers=self.h()
        ).json()["back_merge"]
        self.assertEqual(
            (state["status"], state["pr_number"], state["trigger"]),
            ("waiting", 20, "sync develop"),
        )
        self.assertEqual(
            [m["subject"] for m in state["missing"]], ["fix(auth): expiry"]
        )

    def test_a_developer_cannot_sync(self):
        from tests.support import seat_everywhere

        with self.app.state.db.session() as s:
            seat_everywhere(s, "developer", self.user_id)

        res = self.client.post(
            "/api/v1/projects/p1/apps/a1/sync-develop",
            json={"dry_run": False},
            headers=self.h(),
        )

        self.assertEqual(res.status_code, 403, res.text)


class ReleaseHandlerTest(BackMergeCase):
    def run_release(self, result: dict) -> None:
        from app.services.jobs.handlers import JobHandlers

        handlers = JobHandlers(self.app.state.db, self.app.state.sealer, self.registry)

        with (
            mock.patch(
                "app.services.jobs.handlers.ReleasesService.release",
                return_value=result,
            ),
            mock.patch.object(JobHandlers, "_record_release"),
            mock.patch.object(JobHandlers, "_snapshot"),
            mock.patch.object(JobHandlers, "import_activity"),
        ):
            handlers.release(
                {
                    "path": f"apps/{self.registry_id}/release",
                    "method": "POST",
                    "registry_id": self.registry_id,
                    "organization_id": self.org["id"],
                    "app_id": "a1",
                    "body": {"level": "patch", "dry_run": False},
                }
            )

    def test_a_stable_release_queues_the_back_merge(self):
        self.run_release({"next": "1.0.1", "branch": "main", "prerelease": False})

        self.assertEqual(len(self.jobs(Kind.BACK_MERGE)), 1)

    def test_a_prerelease_queues_nothing(self):
        self.run_release(
            {"next": "1.1.0-rc.1", "branch": "develop", "prerelease": True}
        )

        self.assertEqual(self.jobs(Kind.BACK_MERGE), [])


class SyncedReleaseTest(CloneFreeReleaseTest):
    def setUp(self):
        super().setUp()
        self.host.refs = RemoteRefs(
            branches={
                "main": "m1abcdef",
                "develop": "d1abcdef",
                "feature/7-login": "f1abcdef",
            },
            tags={"v1.0.0": "t1abcdef"},
            default_branch="main",
        )

    def test_a_release_from_develop_behind_main_is_refused_naming_the_open_sync(self):
        from action_platform.core.flow.sync import BehindError
        from app.repositories.activity import BackMerges

        with self.app.state.db.session() as s:
            BackMerges(s).opened(
                self.org["id"],
                "a1",
                {
                    "stable": "main",
                    "ref": "1.0.1",
                    "branch": "chore/sync-main-1.0.1",
                    "status": "pending",
                    "reason": "CI failed on m1abcdef",
                    "pr_number": 20,
                    "pr_url": "https://github.com/acme/demo/pull/20",
                },
                [],
            )
            s.commit()

        with self.assertRaises(BehindError) as raised:
            self.release(level="patch", branch="develop", dry_run=True)

        text = str(raised.exception)
        self.assertIn("develop is missing 1 commit(s) of main", text)
        self.assertIn("feat: login", text)
        self.assertIn("#20", text)
        self.writes.assert_not_called()

    def test_a_release_from_main_is_not_guarded(self):
        self.assertEqual(self.release(level="patch", dry_run=True)["next"], "1.0.1")


class BehindReadsTest(BackMergeCase):
    def test_the_branch_policy_shows_develop_behind_main(self):
        res = self.client.get(
            f"/api/v1/apps/{self.registry_id}/gitflow", headers=self.h()
        )

        self.assertEqual(res.status_code, 200, res.text)
        body = res.json()
        self.assertEqual(body["stable"], "main")
        self.assertEqual([m["subject"] for m in body["behind"]], ["fix(auth): expiry"])

    def readiness(self, tag: str):
        from app.schemas import SourceCredentials
        from app.services.releases.readiness import ReadinessService

        self.host.refs.tags[tag] = "r1abcdef"

        return ReadinessService(
            self.registry, credentials=SourceCredentials(kind="github", token="ghp")
        )._synced(self.registry_id, tag)

    def test_a_prerelease_lacking_main_warns_in_readiness(self):
        check = self.readiness("v1.1.0-rc.1")

        self.assertEqual(
            (check.id, check.ok, check.severity), ("synced", False, "warning")
        )
        self.assertIn("fix(auth): expiry", check.detail)
        self.assertFalse(check.blocking)

    def test_a_stable_tag_main_moved_past_warns_with_the_commits_and_a_patch(self):
        check = self.readiness("v1.0.1")

        self.assertEqual(
            (check.id, check.ok, check.severity), ("synced", False, "warning")
        )
        self.assertIn("main has 1 commit(s) past v1.0.1", check.detail)
        self.assertIn("fix(auth): expiry", check.detail)
        self.assertIn("patch release from main", check.fix)
        self.assertFalse(check.blocking)
