"""action_platform.core.flow.workflow — pull request proposals from a git-flow branch and opening through the host."""

from __future__ import annotations

from action_platform.core.context import PRRef
from action_platform.core.flow import workflow
from action_platform.core.flow.local.repository import Repository
from action_platform.core.flow.workflow import (
    GitFlow,
    PullRequestError,
    PushError,
)
from tests.support import TempCase, git, repo_with_origin


class PullRequestTest(TempCase):
    def setUp(self):
        super().setUp()
        self.repo = repo_with_origin(
            self.tmp_path, files={}, message="chore: bootstrap"
        )
        git(self.repo, "checkout", "-qb", "develop")
        git(self.repo, "push", "-q", "-u", "origin", "develop")
        git(self.repo, "checkout", "-qb", "feature/7-login")
        git(self.repo, "commit", "-q", "--allow-empty", "-m", "feat(login): form")
        git(self.repo, "commit", "-q", "--allow-empty", "-m", "test(login): cover form")
        git(self.repo, "commit", "-q", "--allow-empty", "-m", "fix(login): trim email")

    def test_proposal_targets_develop_and_describes_commits(self):
        proposal = GitFlow(self.repo).propose()

        self.assertEqual(proposal.head, "feature/7-login")
        self.assertEqual(proposal.base, "develop")
        self.assertEqual(proposal.title, "feat(login): form")
        self.assertIn("### Features", proposal.body)
        self.assertIn("**login:** form", proposal.body)
        self.assertIn("### Bug Fixes", proposal.body)
        self.assertEqual(len(proposal.commits), 3)

    def test_hotfix_targets_main(self):
        git(self.repo, "checkout", "-q", "main")
        git(self.repo, "checkout", "-qb", "hotfix/9")
        git(self.repo, "commit", "-q", "--allow-empty", "-m", "fix: prod is down")

        self.assertEqual(GitFlow(self.repo).propose().base, "main")

    def test_refuses_wrong_target_and_protected_head(self):
        with self.assertRaisesRegex(PullRequestError, "may not merge"):
            GitFlow(self.repo).propose(base="main")

        git(self.repo, "checkout", "-q", "main")

        with self.assertRaisesRegex(PullRequestError, "protected"):
            GitFlow(self.repo).propose()

    def test_refuses_bad_commits(self):
        git(self.repo, "commit", "-q", "--allow-empty", "-m", "wip")

        with self.assertRaisesRegex(PullRequestError, "git-flow"):
            GitFlow(self.repo).propose()

    def test_open_pushes_and_calls_host(self):
        (self.repo / "platform.toml").write_text(
            '[project]\nname = "x"\n[source_host]\nkind = "github"\nrepo = "acme/x"\n',
            encoding="utf-8",
        )
        git(self.repo, "add", "platform.toml")
        git(self.repo, "commit", "-q", "-m", "chore(platform): install")
        calls: dict = {}

        class Host:
            name = "fake"
            repo = "acme/x"

            def open_pr(self, ctx, base, head, title, body, draft=False):
                calls.update(base=base, head=head, title=title, draft=draft)
                return PRRef(number=1, url="https://example.com/pr/1")

        self.patch(
            workflow.Config,
            "from_toml",
            classmethod(lambda cls, p: type("C", (), {"source_host": Host()})()),
        )

        ref = GitFlow(self.repo).open_pr(draft=True)

        self.assertEqual(ref.number, 1)
        self.assertEqual(
            calls,
            {
                "base": "develop",
                "head": "feature/7-login",
                "title": "feat(login): form",
                "draft": True,
            },
        )
        self.assertIn(
            "feature/7-login", git(self.repo, "ls-remote", "--heads", "origin")
        )


class OpenPullRequestTest(TempCase):
    def setUp(self):
        super().setUp()
        self.repo = repo_with_origin(
            self.tmp_path, files={}, message="chore: bootstrap"
        )
        git(self.repo, "checkout", "-qb", "develop")
        git(self.repo, "push", "-q", "-u", "origin", "develop")
        git(self.repo, "checkout", "-qb", "feature/7-login")
        git(self.repo, "commit", "-q", "--allow-empty", "-m", "feat(login): form")
        self.calls: list[tuple] = []
        self.found: PRRef | None = None
        self.merged: PRRef | None = None
        self.merged_sha: str | None = None
        calls = self.calls
        test = self

        class Host:
            name = "fake"
            repo = "acme/x"

            def open_pr(self, ctx, base, head, title, body, draft=False):
                calls.append(("open", head, base))
                return PRRef(number=1, url="https://example.com/pr/1")

            def open_pull_request_for(self, repo, head, base):
                calls.append(("find", repo, head, base))
                return test.found

            def update_pull_request(self, repo, number, body):
                calls.append(("update", repo, number, body))

            def merged_pull_request_for(self, repo, head, base, sha):
                calls.append(("merged", repo, head, base))

                return test.merged if sha == test.merged_sha else None

        host = Host()
        self.patch(
            workflow.Config,
            "from_toml",
            classmethod(lambda cls, p: type("C", (), {"source_host": host})()),
        )

    def remote_head(self) -> str:
        return git(
            self.repo, "ls-remote", "origin", "refs/heads/feature/7-login"
        ).split()[0]

    def test_opens_when_the_branch_has_no_pull_request(self):
        ref = GitFlow(self.repo).open_pr()

        self.assertEqual((ref.number, ref.existing, ref.pushed), (1, False, 1))
        self.assertEqual(
            self.calls,
            [
                ("merged", "acme/x", "feature/7-login", "develop"),
                ("find", "acme/x", "feature/7-login", "develop"),
                ("open", "feature/7-login", "develop"),
            ],
        )

    def test_a_head_that_was_already_merged_is_refused_and_not_pushed(self):
        self.merged = PRRef(number=10, url="https://example.com/pr/10", existing=True)
        self.merged_sha = git(self.repo, "rev-parse", "HEAD")

        with self.assertRaisesRegex(PullRequestError, "already merged.*#10"):
            GitFlow(self.repo).open_pr()

        self.assertEqual([c[0] for c in self.calls], ["merged"])
        self.assertEqual(
            git(self.repo, "ls-remote", "origin", "refs/heads/feature/7-login"), ""
        )

    def test_a_branch_with_commits_after_the_merged_head_opens_a_pull_request(self):
        self.merged = PRRef(number=10, url="https://example.com/pr/10", existing=True)
        self.merged_sha = git(self.repo, "rev-parse", "HEAD")
        git(self.repo, "commit", "-q", "--allow-empty", "-m", "fix(login): trim")

        ref = GitFlow(self.repo).open_pr()

        self.assertEqual(ref.number, 1)
        self.assertIn(("open", "feature/7-login", "develop"), self.calls)

    def test_an_open_pull_request_gets_the_new_commits_and_is_reported(self):
        GitFlow(self.repo).open_pr()
        self.found = PRRef(number=1, url="https://example.com/pr/1", existing=True)
        self.calls.clear()
        git(self.repo, "commit", "-q", "--allow-empty", "-m", "fix(login): trim")

        ref = GitFlow(self.repo).open_pr()

        self.assertEqual(
            (ref.number, ref.existing, ref.updated, ref.pushed), (1, True, False, 1)
        )
        self.assertEqual(
            self.calls,
            [
                ("merged", "acme/x", "feature/7-login", "develop"),
                ("find", "acme/x", "feature/7-login", "develop"),
            ],
        )
        self.assertEqual(self.remote_head(), git(self.repo, "rev-parse", "HEAD"))

    def test_body_replaces_the_description_of_the_open_pull_request(self):
        GitFlow(self.repo).open_pr()
        self.found = PRRef(number=1, url="https://example.com/pr/1", existing=True)
        self.calls.clear()

        ref = GitFlow(self.repo).open_pr(body="new body")

        self.assertEqual((ref.existing, ref.updated, ref.pushed), (True, True, 0))
        self.assertIn(("update", "acme/x", 1, "new body"), self.calls)

    def test_a_branch_that_diverged_from_origin_is_refused_not_forced(self):
        GitFlow(self.repo).open_pr()
        before = self.remote_head()
        git(
            self.repo,
            "commit",
            "-q",
            "--amend",
            "--allow-empty",
            "-m",
            "feat(login): page",
        )

        with self.assertRaisesRegex(PushError, "never force-pushes"):
            GitFlow(self.repo).open_pr()

        self.assertEqual(self.remote_head(), before)


class PromotionTest(TempCase):
    def setUp(self):
        super().setUp()
        self.repo = repo_with_origin(
            self.tmp_path, files={}, message="chore: bootstrap"
        )
        git(self.repo, "checkout", "-qb", "develop")
        git(self.repo, "commit", "-q", "--allow-empty", "-m", "feat(login): form")
        git(self.repo, "push", "-q", "-u", "origin", "develop")

    def test_develop_is_proposed_into_main(self):
        proposal = GitFlow(self.repo).propose(base="main")

        self.assertEqual((proposal.head, proposal.base), ("develop", "main"))
        self.assertEqual(GitFlow(self.repo).propose().base, "main")

    def test_release_and_hotfix_are_proposed_into_main(self):
        for branch in ("release/1.2.0", "hotfix/9"):
            git(self.repo, "checkout", "-q", "develop")
            git(self.repo, "checkout", "-qb", branch)
            git(self.repo, "commit", "-q", "--allow-empty", "-m", "fix: prod is down")

            self.assertEqual(GitFlow(self.repo).propose(base="main").head, branch)

    def test_main_and_develop_into_develop_stay_refused(self):
        with self.assertRaisesRegex(PullRequestError, "may not merge"):
            GitFlow(self.repo).propose(base="develop")

        git(self.repo, "checkout", "-q", "main")

        with self.assertRaisesRegex(PullRequestError, "protected"):
            GitFlow(self.repo).propose(base="develop")

        with self.assertRaisesRegex(PullRequestError, "protected"):
            GitFlow(self.repo).propose()

    def test_open_from_develop_does_not_push_it(self):
        (self.repo / "platform.toml").write_text(
            '[project]\nname = "x"\n[source_host]\nkind = "github"\nrepo = "acme/x"\n',
            encoding="utf-8",
        )
        git(self.repo, "add", "platform.toml")
        git(self.repo, "commit", "-q", "-m", "chore(platform): install")
        remote = git(self.repo, "ls-remote", "origin", "refs/heads/develop")
        calls: list = []

        class Host:
            name = "fake"
            repo = "acme/x"

            def open_pr(self, ctx, base, head, title, body, draft=False):
                calls.append((head, base))
                return PRRef(number=3, url="https://example.com/pr/3")

        self.patch(
            workflow.Config,
            "from_toml",
            classmethod(lambda cls, p: type("C", (), {"source_host": Host()})()),
        )

        ref = GitFlow(self.repo).open_pr(base="main")

        self.assertEqual((ref.number, ref.pushed), (3, 0))
        self.assertEqual(calls, [("develop", "main")])
        self.assertEqual(
            git(self.repo, "ls-remote", "origin", "refs/heads/develop"), remote
        )


class PushTest(TempCase):
    def setUp(self):
        super().setUp()
        self.repo = repo_with_origin(
            self.tmp_path, files={}, message="chore: bootstrap"
        )
        git(self.repo, "checkout", "-qb", "develop")
        git(self.repo, "push", "-q", "-u", "origin", "develop")
        git(self.repo, "checkout", "-qb", "bugfix/9-lockfile")
        git(self.repo, "commit", "-q", "--allow-empty", "-m", "fix(deps): bump lodash")

    def test_creates_the_branch_upstream_then_sends_only_new_commits(self):
        first = GitFlow(self.repo).push()
        git(self.repo, "commit", "-q", "--allow-empty", "-m", "fix(deps): relock")
        second = GitFlow(self.repo).push()
        third = GitFlow(self.repo).push()

        self.assertEqual(
            (first.created, first.commits), (True, ["fix(deps): bump lodash"])
        )
        self.assertEqual(
            (second.created, second.commits), (False, ["fix(deps): relock"])
        )
        self.assertEqual(third.commits, [])

    def test_refuses_a_protected_branch(self):
        git(self.repo, "checkout", "-q", "develop")

        with self.assertRaisesRegex(PushError, "protected"):
            GitFlow(self.repo).push()

    def test_refuses_a_branch_that_fails_the_audit(self):
        git(self.repo, "commit", "-q", "--allow-empty", "-m", "wip")

        with self.assertRaisesRegex(PushError, "git-flow"):
            GitFlow(self.repo).push()

        self.assertNotIn(
            "bugfix/9-lockfile", git(self.repo, "ls-remote", "--heads", "origin")
        )


class CommitAndBundleTest(TempCase):
    def setUp(self):
        super().setUp()
        self.repo = repo_with_origin(
            self.tmp_path, files={}, message="chore: bootstrap"
        )
        git(self.repo, "checkout", "-qb", "develop")
        git(self.repo, "push", "-q", "-u", "origin", "develop")
        git(self.repo, "checkout", "-qb", "bugfix/9-lockfile")
        (self.repo / "package-lock.json").write_text("{}\n", encoding="utf-8")
        (self.repo / "notes.txt").write_text("x\n", encoding="utf-8")

    def test_commit_stages_only_the_named_files(self):
        GitFlow(self.repo).commit(["package-lock.json"], "fix(deps): relock")

        self.assertEqual(
            git(self.repo, "show", "--name-only", "--pretty=format:%s", "HEAD"),
            "fix(deps): relock\npackage-lock.json",
        )
        self.assertIn("notes.txt", git(self.repo, "status", "--porcelain"))

    def test_commit_refuses_a_bad_message_a_protected_branch_and_no_files(self):
        with self.assertRaisesRegex(PushError, "not a conventional commit"):
            GitFlow(self.repo).commit(["package-lock.json"], "relock")

        with self.assertRaisesRegex(PushError, "name the files"):
            GitFlow(self.repo).commit([], "fix(deps): relock")

        git(self.repo, "checkout", "-q", "develop")

        with self.assertRaisesRegex(PushError, "protected"):
            GitFlow(self.repo).commit(["package-lock.json"], "fix(deps): relock")

        self.assertEqual(git(self.repo, "log", "-1", "--pretty=%s"), "chore: bootstrap")

    def test_bundle_carries_only_the_commits_origin_lacks(self):
        flow = GitFlow(self.repo)
        flow.commit(["package-lock.json"], "fix(deps): relock")
        flow.push()
        flow.commit(["notes.txt"], "docs: note")
        path = self.tmp_path / "out.bundle"

        pushed = flow.bundle(path)

        self.assertEqual((pushed.created, pushed.commits), (False, ["docs: note"]))
        self.assertEqual(
            Repository(self.repo).bundle_heads(path), ["refs/heads/bugfix/9-lockfile"]
        )
        self.assertIn(
            git(self.repo, "rev-parse", "origin/bugfix/9-lockfile"),
            git(self.repo, "bundle", "verify", str(path)),
        )

    def test_bundle_refuses_nothing_new_and_a_failing_audit(self):
        flow = GitFlow(self.repo)
        flow.commit(["package-lock.json"], "fix(deps): relock")
        flow.push()

        with self.assertRaisesRegex(PushError, "already has every commit"):
            flow.bundle(self.tmp_path / "a.bundle")

        git(self.repo, "commit", "-q", "--allow-empty", "-m", "wip")

        with self.assertRaisesRegex(PushError, "git-flow"):
            flow.bundle(self.tmp_path / "b.bundle")

    def test_bundle_refuses_one_over_the_limit(self):
        self.patch(workflow, "MAX_BUNDLE_BYTES", 10)
        GitFlow(self.repo).commit(["package-lock.json"], "fix(deps): relock")

        with self.assertRaisesRegex(PushError, "the platform accepts"):
            GitFlow(self.repo).bundle(self.tmp_path / "c.bundle")
