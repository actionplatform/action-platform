"""Merging a pull request through the gate: app.release and the release scope, a dry run inline, the merge as a job, the gates refusing, and a host that does not merge saying so."""

from __future__ import annotations

import unittest
from unittest import mock

from action_platform.core.context import CommitRow, MergeRef, PullRequestState
from app.services.jobs.kinds import Kind
from tests.support import seat_everywhere
from tests.test_clone_free import CloneFreeCase, HostRepository

try:
    from fastapi.testclient import TestClient
except ImportError:
    TestClient = None


class MergingHost(HostRepository):
    def __init__(self) -> None:
        super().__init__()
        self.state = PullRequestState(
            number=7,
            url="https://github.com/acme/demo/pull/7",
            head="feature/7-login",
            base="main",
            sha="f1abcdef0000",
            state="open",
            draft=False,
            checks="success",
            reviews="approved",
        )
        self.merged: list[tuple] = []

    def compare(self, repo, base, head):
        return [CommitRow(sha="f1", subject="feat: login", author=None, date=None)]

    def pull_request(self, repo, number):
        return self.state

    def merge_pull_request(self, repo, number, method, sha):
        self.merged.append((repo, number, method, sha))

        return MergeRef(number=number, sha="merge1")


@unittest.skipUnless(TestClient, "fastapi is not installed")
class MergeTest(CloneFreeCase):
    def setUp(self):
        super().setUp()
        self.host = MergingHost()

    def patches(self) -> list:
        return super().patches() + [
            mock.patch(
                "app.services.activity.merge.build_source_host",
                side_effect=lambda *a, **k: self.host,
            ),
        ]

    def merge(self, body: dict, token: str | None = None):
        return self.client.post(
            "/api/v1/projects/-/apps/a1/merge", json=body, headers=self.h(token)
        )

    def test_a_dry_run_answers_the_gates_and_the_method_inline(self):
        res = self.merge({"number": 7})

        self.assertEqual(res.status_code, 200, res.text)
        body = res.json()
        self.assertEqual(
            (body["ok"], body["method"], body["merged"], body["checked_commits"]),
            (True, "squash", False, 1),
        )
        self.assertEqual(self.host.merged, [])

    def test_the_method_configured_for_the_kind_wins(self):
        from app.repositories.configuration.config_store import ConfigStore

        ConfigStore(self.app.state.db).set(
            self.registry_id,
            {
                "source_host": {"kind": "github", "repo": "acme/demo"},
                "gitflow": {"merge": {"feature": "rebase"}},
            },
        )

        self.assertEqual(self.merge({"number": 7}).json()["method"], "rebase")

    def configure(self, **project) -> None:
        from app.repositories.configuration.config_store import ConfigStore

        ConfigStore(self.app.state.db).set(
            self.registry_id,
            {
                "source_host": {"kind": "github", "repo": "acme/demo"},
                "project": project,
            },
        )

    def test_an_app_without_ci_merges_with_no_check_reported(self):
        self.configure(ci="none")
        self.host.state.checks = None
        body = self.merge({"number": 7}).json()

        self.assertTrue(body["ok"], body)
        self.assertEqual(
            body["notes"],
            ["CI is not configured for this app, so no checks were required"],
        )

    def test_an_app_without_ci_is_still_blocked_by_a_failed_check(self):
        self.configure(ci="none")
        self.host.state.checks = "failure"
        body = self.merge({"number": 7}).json()

        self.assertFalse(body["ok"])
        self.assertEqual(body["notes"], [])

    def test_an_app_with_ci_needs_a_reported_check(self):
        self.configure(ci="github")
        self.host.state.checks = None
        body = self.merge({"number": 7}).json()

        self.assertFalse(body["ok"])
        self.assertIn("no CI check reported on f1abcdef0000", body["problems"])

    def test_a_merge_is_a_job_the_worker_runs(self):
        from app.services.jobs.worker import Worker

        res = self.merge({"number": 7, "dry_run": False})

        self.assertEqual(res.status_code, 202, res.text)
        job = res.json()["job"]

        Worker(self.app.state.db, self.app.state.secrets, "test").run(
            once=True, kinds=[Kind.MERGE]
        )
        done = self.client.get(f"/api/v1/jobs/{job}", headers=self.h()).json()

        self.assertEqual(done["kind"], "merge")
        self.assertEqual(done["status"], "done", done)
        self.assertEqual(done["result"]["merge_sha"], "merge1")
        self.assertEqual(self.host.merged, [("acme/demo", 7, "squash", "f1abcdef0000")])

    def test_a_merge_that_fails_a_gate_is_refused(self):
        from app.services.jobs.worker import Worker

        self.host.state.checks = "failure"
        preview = self.merge({"number": 7}).json()

        self.assertFalse(preview["ok"])
        self.assertIn("CI failed on f1abcdef0000", preview["problems"])

        job = self.merge({"number": 7, "dry_run": False}).json()["job"]
        Worker(self.app.state.db, self.app.state.secrets, "test").run(
            once=True, kinds=[Kind.MERGE]
        )
        done = self.client.get(f"/api/v1/jobs/{job}", headers=self.h()).json()

        self.assertEqual(done["status"], "failed", done)
        self.assertIn("cannot be merged", done["error"])
        self.assertEqual(self.host.merged, [])

    def test_a_token_without_the_release_scope_is_refused(self):
        res = self.merge({"number": 7}, self.token("read write"))

        self.assertEqual(res.status_code, 403, res.text)
        self.assertIn("app.release", res.json()["detail"])

    def test_a_developer_is_refused(self):
        with self.app.state.db.session() as s:
            seat_everywhere(s, "developer", self.user_id)

        res = self.merge({"number": 7})

        self.assertEqual(res.status_code, 403, res.text)
        self.assertIn("lacks app.release", res.json()["detail"])

    def test_a_host_that_does_not_merge_says_so(self):
        self.host = HostRepository()

        res = self.merge({"number": 7})

        self.assertEqual(res.status_code, 400, res.text)
        self.assertIn("does not merge pull requests on github", res.json()["detail"])


class DeletingHost(MergingHost):
    def __init__(self, recreates: bool = True) -> None:
        super().__init__()
        self.state.head = "develop"
        self.state.sha = "d1abcdef0000"
        self.refs.branches["develop"] = "d1abcdef0000"
        self.created: list[tuple[str, str]] = []

        if recreates:
            self.create_branch = self._create_branch

    def compare(self, repo, base, head):
        return [CommitRow(sha="d1", subject="feat: login", author=None, date=None)]

    def merge_pull_request(self, repo, number, method, sha):
        self.refs.branches.pop(self.state.head, None)

        return super().merge_pull_request(repo, number, method, sha)

    def _create_branch(self, branch, sha):
        self.created.append((branch, sha))
        self.refs.branches[branch] = sha

        return True


@unittest.skipUnless(TestClient, "fastapi is not installed")
class LongLivedHeadTest(CloneFreeCase):
    def setUp(self):
        super().setUp()
        self.host = DeletingHost()

    def patches(self) -> list:
        return super().patches() + [
            mock.patch(
                "app.services.activity.merge.build_source_host",
                side_effect=lambda *a, **k: self.host,
            ),
        ]

    def merge(self, body: dict):
        return self.client.post(
            "/api/v1/projects/-/apps/a1/merge", json=body, headers=self.h()
        )

    def run_merge(self) -> dict:
        from app.services.jobs.worker import Worker

        job = self.merge({"number": 7, "dry_run": False}).json()["job"]
        Worker(self.app.state.db, self.app.state.secrets, "test").run(
            once=True, kinds=[Kind.MERGE]
        )

        return self.client.get(f"/api/v1/jobs/{job}", headers=self.h()).json()

    def test_the_dry_run_warns_that_the_head_is_long_lived(self):
        body = self.merge({"number": 7}).json()

        self.assertTrue(body["ok"], body)
        self.assertTrue(
            any("develop is a long-lived branch" in n for n in body["notes"]), body
        )

    def test_a_head_deleted_on_merge_is_restored(self):
        done = self.run_merge()

        self.assertEqual(done["status"], "done", done)
        self.assertEqual(self.host.created, [("develop", "d1abcdef0000")])
        self.assertIn("develop", self.host.refs.branches)
        self.assertTrue(
            any("restored it at d1abcdef0000" in n for n in done["result"]["notes"])
        )

    def test_a_head_kept_by_the_host_is_left_alone(self):
        self.host.merge_pull_request = lambda repo, number, method, sha: MergeRef(
            number=number, sha="merge1"
        )
        done = self.run_merge()

        self.assertEqual(done["status"], "done", done)
        self.assertEqual(self.host.created, [])

    def test_a_host_that_cannot_create_branches_says_so(self):
        self.host = DeletingHost(recreates=False)
        done = self.run_merge()

        self.assertEqual(done["status"], "done", done)
        self.assertTrue(
            any("cannot recreate it" in n for n in done["result"]["notes"]), done
        )

    def test_a_host_that_would_delete_an_unprotected_head_is_told_not_to(self):
        kept: list[bool] = []
        self.host.deletes_merged_heads = lambda: not kept
        self.host.keep_merged_heads = lambda: kept.append(True)
        self.host.blocks_deletion = lambda branch: False

        def merged_after_keeping(repo, number, method, sha):
            self.assertEqual(kept, [True])

            return MergeRef(number=number, sha="merge1")

        self.host.merge_pull_request = merged_after_keeping
        dry = self.merge({"number": 7}).json()

        self.assertEqual(kept, [])
        self.assertTrue(
            any("turns `delete_branch_on_merge` off" in n for n in dry["notes"]), dry
        )

        done = self.run_merge()

        self.assertEqual(done["status"], "done", done)
        self.assertEqual(kept, [True])
        self.assertEqual(self.host.created, [])

    def test_a_protected_head_leaves_the_setting_alone(self):
        kept: list[bool] = []
        self.host.deletes_merged_heads = lambda: True
        self.host.keep_merged_heads = lambda: kept.append(True)
        self.host.blocks_deletion = lambda branch: True
        done = self.run_merge()

        self.assertEqual(done["status"], "done", done)
        self.assertEqual(kept, [])
