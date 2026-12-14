"""Pushing a branch committed outside the platform through the gate: the commits arrive as a git bundle, git-flow is checked again on the platform, the push runs as an app.flow job with the platform's credentials and the pull request is opened or updated in the same job."""

from __future__ import annotations

import base64
import unittest
from unittest import mock

from action_platform.core.context import PRRef
from action_platform.core.exception import ActionPlatformError
from action_platform.core.flow.local.repository import Repository
from action_platform.testing.fixtures import git
from app.services.jobs.kinds import Kind
from tests.support import seat_everywhere
from tests.test_access import GateCase

try:
    from fastapi.testclient import TestClient
except ImportError:
    TestClient = None


@unittest.skipUnless(TestClient, "fastapi is not installed")
class PushBranchTest(GateCase):
    def setUp(self):
        super().setUp()
        from app.core.db.models import App, SourceHost

        self.registry_id = self.register()

        with self.app.state.db.session() as s:
            s.add(
                SourceHost(
                    id="h1",
                    organization_id=self.org["id"],
                    kind="github",
                    name="GitHub",
                    auth_kind="token",
                    token_encrypted=self.app.state.sealer.seal("ghp"),
                )
            )
            s.get(App, "a1").source_host_id = "h1"

        self.local = self.tmp_path / "local"
        git(self.tmp_path, "clone", "-q", self.url, str(self.local))
        git(self.local, "checkout", "-qb", "bugfix/9-lockfile")
        (self.local / "package-lock.json").write_text("{}\n", encoding="utf-8")
        git(self.local, "add", "package-lock.json")
        git(self.local, "commit", "-q", "-m", "fix(deps): relock lodash")

    def bundle(self, branch: str = "bugfix/9-lockfile") -> str:
        path = self.tmp_path / "out.bundle"
        Repository(self.local).bundle(branch, path)

        return base64.b64encode(path.read_bytes()).decode()

    def push(self, body: dict, token: str | None = None):
        return self.client.post(
            "/api/v1/projects/-/apps/a1/push", json=body, headers=self.h(token)
        )

    def run_jobs(self) -> None:
        from app.services.jobs.worker import Worker

        Worker(self.app.state.db, self.app.state.secrets, "test").run(
            once=True, kinds=[Kind.PUSH]
        )

    def job(self, id: str) -> dict:
        return self.client.get(f"/api/v1/jobs/{id}", headers=self.h()).json()

    def app_branch(self) -> str:
        from app.repositories.workspace.source import get_registry

        entry = get_registry().get(self.registry_id)

        return entry.branch or entry.default_branch

    def origin_has(self, branch: str) -> str:
        return git(self.repo, "branch", "--list", branch)

    def test_the_push_is_a_job_that_lands_the_commits_on_the_code_host(self):
        res = self.push({"branch": "bugfix/9-lockfile", "bundle": self.bundle()})

        self.assertEqual(res.status_code, 202, res.text)
        job = res.json()["job"]
        self.run_jobs()
        done = self.job(job)

        self.assertEqual((done["kind"], done["status"]), ("push", "done"), done)
        self.assertEqual(
            done["result"]["commits"], ["fix(deps): relock lodash"], done["result"]
        )
        self.assertTrue(done["result"]["created"])
        self.assertEqual(done["by"], "Ana")
        self.assertEqual(
            git(self.repo, "rev-parse", "bugfix/9-lockfile"),
            git(self.local, "rev-parse", "HEAD"),
        )

    def test_the_clone_follows_the_pushed_branch(self):
        self.assertEqual(self.app_branch(), "main")

        job = self.push(
            {"branch": "bugfix/9-lockfile", "bundle": self.bundle()}
        ).json()["job"]
        self.run_jobs()

        self.assertEqual(self.job(job)["status"], "done")
        self.assertEqual(self.app_branch(), "bugfix/9-lockfile")

    def test_a_refused_push_leaves_the_clone_where_it_was(self):
        git(self.local, "commit", "-q", "--allow-empty", "-m", "wip")
        job = self.push(
            {"branch": "bugfix/9-lockfile", "bundle": self.bundle()}
        ).json()["job"]
        self.run_jobs()

        self.assertEqual(self.job(job)["status"], "failed")
        self.assertEqual(self.app_branch(), "main")

    def test_the_clone_goes_back_when_it_cannot_be_moved(self):
        with mock.patch(
            "app.services.activity.push.SnapshotService.take",
            side_effect=ActionPlatformError("clone broke"),
        ):
            job = self.push(
                {"branch": "bugfix/9-lockfile", "bundle": self.bundle()}
            ).json()["job"]
            self.run_jobs()

        done = self.job(job)

        self.assertEqual(done["status"], "failed", done)
        self.assertEqual(self.app_branch(), "main")

    def test_a_commit_that_breaks_git_flow_is_refused_on_the_platform(self):
        git(self.local, "commit", "-q", "--allow-empty", "-m", "wip")
        job = self.push(
            {"branch": "bugfix/9-lockfile", "bundle": self.bundle()}
        ).json()["job"]
        self.run_jobs()
        done = self.job(job)

        self.assertEqual(done["status"], "failed", done)
        self.assertIn("git-flow", done["error"])
        self.assertEqual(self.origin_has("bugfix/9-lockfile"), "")

    def test_a_protected_branch_is_refused(self):
        git(self.local, "checkout", "-q", "main")
        git(self.local, "commit", "-q", "--allow-empty", "-m", "fix: direct")
        job = self.push({"branch": "main", "bundle": self.bundle("main")}).json()["job"]
        self.run_jobs()
        done = self.job(job)

        self.assertEqual(done["status"], "failed", done)
        self.assertIn("protected", done["error"])

    def test_a_bundle_of_another_branch_is_refused(self):
        job = self.push({"branch": "bugfix/10-other", "bundle": self.bundle()}).json()[
            "job"
        ]
        self.run_jobs()
        done = self.job(job)

        self.assertEqual(done["status"], "failed", done)
        self.assertIn("refs/heads/bugfix/10-other and nothing else", done["error"])

    def test_the_pull_request_is_opened_in_the_same_job(self):
        opened: list[tuple] = []

        def open_pr(
            self, ctx=None, base=None, head=None, title=None, body=None, draft=False
        ):
            opened.append((base, head, title))

            return PRRef(number=12, url="https://github.com/acme/demo/pull/12")

        with mock.patch.multiple(
            "action_platform.providers.source.github.SourceGithub",
            open_pr=open_pr,
            open_pull_request_for=lambda self, repo, head, base: None,
            merged_pull_request_for=lambda self, repo, head, base, sha: None,
        ):
            job = self.push(
                {
                    "branch": "bugfix/9-lockfile",
                    "bundle": self.bundle(),
                    "pull_request": True,
                }
            ).json()["job"]
            self.run_jobs()

        done = self.job(job)

        self.assertEqual(done["status"], "done", done)
        self.assertEqual(done["result"]["pull_request"]["number"], 12)
        self.assertEqual(
            opened, [("main", "bugfix/9-lockfile", "fix(deps): relock lodash")]
        )

    def test_a_viewer_is_refused(self):
        with self.app.state.db.session() as s:
            seat_everywhere(s, "viewer", self.user_id)

        res = self.push({"branch": "bugfix/9-lockfile", "bundle": self.bundle()})

        self.assertEqual(res.status_code, 403, res.text)
        self.assertIn("app.flow", res.json()["detail"])

    def test_a_read_token_is_refused(self):
        res = self.push(
            {"branch": "bugfix/9-lockfile", "bundle": self.bundle()},
            self.token("read"),
        )

        self.assertEqual(res.status_code, 403, res.text)

    def test_a_queued_push_is_the_sessions_event_with_its_job(self):
        sessions = "/api/v1/projects/p1/apps/a1/agent-sessions"
        opened = self.client.post(
            sessions, json={"provider": "codex", "title": "Relock"}, headers=self.h()
        ).json()

        res = self.push(
            {
                "branch": "bugfix/9-lockfile",
                "bundle": self.bundle(),
                "session_id": opened["id"],
            }
        )

        self.assertEqual(res.status_code, 202, res.text)
        (event,) = self.client.get(
            f"{sessions}/{opened['id']}/events", headers=self.h()
        ).json()["items"]
        self.assertEqual(event["kind"], "push")
        self.assertEqual(event["status"], "queued")
        self.assertEqual(event["title"], "pushed bugfix/9-lockfile")
        self.assertEqual(event["detail"], f"job {res.json()['job']}")
