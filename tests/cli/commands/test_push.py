"""action_platform.cli.commands.push — named files committed, then the branch pushed locally or through the platform."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

from action_platform.cli.commands import push
from action_platform.remote.credentials import Credentials
from action_platform.remote.schemas import BranchPushed
from tests.support import TempCase, git, repo_with_origin


class PushCommandTest(TempCase):
    def setUp(self):
        super().setUp()
        self.repo = repo_with_origin(
            self.tmp_path, files={}, message="chore: bootstrap"
        )
        git(self.repo, "checkout", "-qb", "bugfix/9-lockfile")
        (self.repo / "package-lock.json").write_text("{}\n", encoding="utf-8")
        self.patch(Path, "cwd", classmethod(lambda cls: self.repo))

    def run_push(self, **kwargs):
        options = {
            "paths": ["package-lock.json"],
            "message": "fix(deps): relock",
            "app": None,
            "local": False,
            "pull_request": False,
            "title": None,
            "body": None,
            "draft": False,
        }
        push.run(**{**options, **kwargs})

    def test_without_a_platform_it_commits_and_pushes_locally(self):
        self.patch(push.credentials, "load", lambda: None)

        self.run_push()

        self.assertEqual(
            git(self.repo, "log", "-1", "--pretty=%s"), "fix(deps): relock"
        )
        self.assertIn(
            "bugfix/9-lockfile", git(self.repo, "ls-remote", "--heads", "origin")
        )

    def test_logged_in_it_hands_the_branch_to_the_platform(self):
        seen: dict = {}
        remote = object()
        self.patch(push.credentials, "load", lambda: Credentials("https://p", "t"))
        self.patch(
            push,
            "_remote_app",
            lambda app: (remote, None, SimpleNamespace(registry_id="a1")),
        )

        def through(r, app_id, root, pull_request, title, body, draft):
            seen.update(remote=r, app=app_id, root=root, pull_request=pull_request)
            return BranchPushed(
                branch="bugfix/9-lockfile", created=True, commits=["fix(deps): relock"]
            )

        self.patch(push, "push_through", through)

        self.run_push(pull_request=True)

        self.assertEqual(
            seen,
            {"remote": remote, "app": "a1", "root": self.repo, "pull_request": True},
        )
        self.assertEqual(
            git(self.repo, "ls-remote", "--heads", "origin", "bugfix/9-lockfile"), ""
        )

    def test_files_and_message_go_together(self):
        self.patch(push.credentials, "load", lambda: None)

        with self.assertRaisesRegex(Exception, "together"):
            self.run_push(message=None)
