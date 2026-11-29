"""Merging a pull request through the gate: app.release and the release scope, a dry run inline, the merge as a job, the gates refusing, and a host that does not merge saying so."""

from __future__ import annotations

import unittest
from unittest import mock

from action_platform.core.context import CommitRow, MergeRef, PullRequestState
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
            once=True, kinds=["merge"]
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
            once=True, kinds=["merge"]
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
        from app.core.db.models import Member

        with self.app.state.db.session() as s:
            s.query(Member).filter_by(user_id=self.user_id).update(
                {"role": "developer"}
            )

        res = self.merge({"number": 7})

        self.assertEqual(res.status_code, 403, res.text)
        self.assertIn("lacks app.release", res.json()["detail"])

    def test_a_host_that_does_not_merge_says_so(self):
        self.host = HostRepository()

        res = self.merge({"number": 7})

        self.assertEqual(res.status_code, 400, res.text)
        self.assertIn("does not merge pull requests on github", res.json()["detail"])
