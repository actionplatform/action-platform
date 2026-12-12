"""action_platform.core.release.release — rc off main, stable on main through a merged pull request, components, refusals before writing."""

from __future__ import annotations

import subprocess
from pathlib import Path
from unittest import mock

from action_platform.core.config import Config
from action_platform.core.context import (
    CommitRow,
    MergeRef,
    PRRef,
    PullRequestRow,
    PullRequestState,
    ReleaseRef,
)
from action_platform.core.exception import ProviderError, ReleaseError
from action_platform.core.flow.local.repository import Repository
from action_platform.core.flow.sync import BehindError
from action_platform.core.release import landing, release as releasing
from tests.support import TempCase, git as run, repo_with_origin

REFUSE_MAIN = """#!/bin/sh
while read old new ref; do
  if [ "$ref" = "refs/heads/main" ]; then
    echo "Changes must be made through a pull request" >&2
    exit 1
  fi
done
"""


class OriginHost:
    """The code host of a bare origin that refuses every push to main, the way a ruleset does: pull requests are merged on the host side, with a merge commit."""

    name = "origin"
    repo = "acme/x"
    token = None

    def __init__(self, origin: Path) -> None:
        self.origin = origin
        self.rules: list[str] = []
        self.checks = "success"
        self.prs: list[dict] = []
        self.releases: list[str] = []
        hook = origin / "hooks" / "pre-receive"
        hook.write_text(REFUSE_MAIN, encoding="utf-8")
        hook.chmod(0o755)

    def detect(self, remote_url):
        return True

    def create_tag(self, ctx, tag):
        return None

    def create_release(
        self, ctx, tag, notes, prerelease=False, name=None, latest=True, **_
    ):
        self.releases.append(tag)

        return ReleaseRef(id=tag, tag=tag, url="")

    def open_pr(self, ctx, base, head, title, body, draft=False):
        self.prs.append({"base": base, "head": head, "title": title})

        return PRRef(number=len(self.prs), url=f"https://host/pr/{len(self.prs)}")

    def merge_rules(self, branch):
        return self.rules

    def pull_request(self, repo, number):
        opened = self.prs[number - 1]

        return PullRequestState(
            number=number,
            url=f"https://host/pr/{number}",
            head=opened["head"],
            base=opened["base"],
            sha=run(self.origin, "rev-parse", f"refs/heads/{opened['head']}"),
            state="open",
            draft=False,
            checks=self.checks,
            reviews=None,
        )

    def merge_pull_request(self, repo, number, method, head):
        self.method = method
        base = self.prs[number - 1]["base"]
        tree = run(self.origin, "merge-tree", "--write-tree", base, head)
        sha = run(
            self.origin,
            "commit-tree",
            tree,
            "-p",
            base,
            "-p",
            head,
            "-m",
            f"Merge pull request #{number}",
        )
        run(self.origin, "update-ref", f"refs/heads/{base}", sha)

        return MergeRef(number=number, sha=sha)

    def delete_branch(self, branch):
        run(self.origin, "update-ref", "-d", f"refs/heads/{branch}")

    def commits(self, repo, ref, limit=50, path=None):
        return []

    def compare(self, repo, base, head):
        subjects = run(self.origin, "log", "--format=%s", f"{base}..{head}")

        return [
            CommitRow(sha=s, subject=s, author=None, date=None)
            for s in subjects.splitlines()
        ]

    def file(self, repo, ref, path):
        return None

    def listing(self, repo, ref, path):
        return []

    def tags(self, repo):
        return []


class ReleaseCase(TempCase):
    def setUp(self):
        super().setUp()
        self.repo = repo_with_origin(
            self.tmp_path,
            files={
                "LAST_VERSION": "0.3.1\n",
                "platform.toml": '[project]\nname = "x"\n',
            },
            message="chore: bootstrap",
        )
        run(self.repo, "tag", "v0.3.1")
        run(self.repo, "commit", "-q", "--allow-empty", "-m", "feat: x")
        run(self.repo, "push", "-q", "origin", "main", "v0.3.1")
        self.origin = self.tmp_path / "origin.git"
        self.host = OriginHost(self.origin)

    def hosted(self, config: Config | None = None) -> Config:
        config = config or Config()
        config.source_host = self.host

        return config

    def release(self, level: str, prerelease=None):
        return releasing.release(self.hosted(), level, self.repo, prerelease=prerelease)


class SingleProjectTest(ReleaseCase):
    def test_stable_on_main(self):
        ctx = self.release("patch")

        self.assertEqual(ctx.next_version, "0.3.2")
        self.assertIn("v0.3.2", Repository(self.repo).tags())

    def test_main_is_reached_through_a_merged_pull_request_and_never_pushed(self):
        ctx = self.release("patch")

        merge = run(self.origin, "rev-parse", "main")
        self.assertEqual(
            self.host.prs,
            [
                {
                    "base": "main",
                    "head": "release/0.3.2",
                    "title": "chore(release): 0.3.2",
                }
            ],
        )
        self.assertEqual(run(self.origin, "rev-parse", "v0.3.2^{commit}"), merge)
        self.assertEqual(
            run(self.origin, "log", "-1", "--format=%s", "main^2"),
            "chore(release): 0.3.2",
        )
        self.assertEqual(run(self.origin, "show", "main:LAST_VERSION").strip(), "0.3.2")
        self.assertEqual(run(self.origin, "branch", "--list", "release/*"), "")
        self.assertEqual(self.host.releases, ["v0.3.2"])
        self.assertEqual(self.host.method, "merge")
        self.assertEqual(ctx.pull_request, "https://host/pr/1")
        self.assertEqual(run(self.repo, "rev-parse", "HEAD"), merge)
        self.assertEqual(Repository(self.repo).branch, "main")

    def test_a_refused_branch_deletion_leaves_the_release_tagged_and_published(self):
        def refuse(branch):
            raise ProviderError("403 Repository rule violations found")

        self.host.delete_branch = refuse

        with mock.patch.object(landing, "DROP_WAIT", 0):
            ctx = self.release("patch")

        self.assertEqual(ctx.next_version, "0.3.2")
        self.assertEqual(len(ctx.warnings), 1)
        self.assertIn("release/0.3.2", ctx.warnings[0])
        self.assertIn("403 Repository rule violations found", ctx.warnings[0])
        self.assertEqual(
            run(self.origin, "rev-parse", "v0.3.2^{commit}"),
            run(self.origin, "rev-parse", "main"),
        )
        self.assertEqual(self.host.releases, ["v0.3.2"])
        self.assertEqual(
            run(self.origin, "branch", "--list", "release/*").strip(), "release/0.3.2"
        )

    def test_rules_it_cannot_meet_refuse_before_anything_is_written(self):
        self.host.rules = ["1 approving review(s)"]
        before = run(self.repo, "rev-parse", "HEAD")

        with self.assertRaisesRegex(ReleaseError, "1 approving review"):
            self.release("patch")

        self.assertEqual(run(self.repo, "rev-parse", "HEAD"), before)
        self.assertEqual(Repository(self.repo).branch, "main")
        self.assertEqual(self.host.prs, [])
        self.assertEqual(run(self.origin, "branch", "--list", "release/*"), "")

    def test_a_failed_required_check_tags_and_publishes_nothing(self):
        self.host.checks = "failure"
        before = run(self.origin, "rev-parse", "main")

        with self.assertRaisesRegex(ReleaseError, "CI failed"):
            self.release("patch")

        self.assertEqual(run(self.origin, "rev-parse", "main"), before)
        self.assertNotIn("v0.3.2", run(self.origin, "tag"))
        self.assertEqual(self.host.releases, [])

    def test_a_rerun_continues_from_the_release_branch_an_earlier_run_left(self):
        self.host.checks = "failure"

        with self.assertRaisesRegex(ReleaseError, "CI failed"):
            self.release("patch")

        left = run(self.origin, "rev-parse", "release/0.3.2")
        run(self.repo, "checkout", "-q", "main")
        run(self.repo, "branch", "-D", "release/0.3.2")
        self.host.checks = "success"

        ctx = self.release("patch")

        self.assertEqual(ctx.next_version, "0.3.2")
        self.assertEqual(run(self.origin, "rev-parse", "main^2"), left)
        self.assertEqual(
            run(self.origin, "rev-parse", "v0.3.2^{commit}"),
            run(self.origin, "rev-parse", "main"),
        )
        self.assertEqual(self.host.releases, ["v0.3.2"])

    def merge_release_outside_the_job(self):
        self.leave_release_branch()
        self.host.merge_pull_request("acme/x", 1, "merge", "release/0.3.2")
        self.host.releases = []
        run(self.repo, "fetch", "-q", "origin")
        run(self.repo, "reset", "-q", "--hard", "origin/main")

        return run(self.origin, "rev-parse", "main")

    def test_a_release_merged_outside_the_job_is_tagged_not_bumped_again(self):
        merge = self.merge_release_outside_the_job()

        ctx = self.release("patch")

        self.assertEqual(ctx.next_version, "0.3.2")
        self.assertEqual(run(self.origin, "rev-parse", "v0.3.2^{commit}"), merge)
        self.assertEqual(run(self.origin, "rev-parse", "main"), merge)
        self.assertNotIn("v0.3.3", run(self.origin, "tag"))
        self.assertEqual(self.host.releases, ["v0.3.2"])
        self.assertEqual(len(self.host.prs), 1)

    def test_a_dry_run_shows_the_tag_of_the_merged_release(self):
        merge = self.merge_release_outside_the_job()

        ctx = releasing.release(self.hosted(), "patch", self.repo, dry_run=True)

        self.assertEqual(ctx.next_version, "0.3.2")
        self.assertIn(merge[:12], ctx.steps[0])
        self.assertNotIn("v0.3.2", run(self.origin, "tag"))

    def test_a_tagged_release_bumps_as_before(self):
        self.merge_release_outside_the_job()
        self.release("patch")
        self.host.releases = []

        run(self.repo, "commit", "-q", "--allow-empty", "-m", "fix: y")
        ctx = releasing.release(self.hosted(), "patch", self.repo, dry_run=True)

        self.assertEqual(ctx.next_version, "0.3.3")

    def leave_release_branch(self):
        self.host.checks = "failure"

        with self.assertRaisesRegex(ReleaseError, "CI failed"):
            self.release("patch")

        run(self.repo, "checkout", "-q", "main")
        run(self.repo, "branch", "-D", "release/0.3.2")
        self.host.checks = "success"

        return run(self.origin, "rev-parse", "release/0.3.2")

    def test_a_rerun_reuses_the_release_pull_request_an_earlier_run_left_open(self):
        left = self.leave_release_branch()
        host = self.host

        def refuse(ctx, base, head, title, body, draft=False):
            raise ProviderError(f"a pull request for branch {head} already exists")

        def open_for(repo, head, base):
            return PRRef(number=1, url="https://host/pr/1")

        host.open_pr = refuse
        host.open_pull_request_for = open_for
        host.update_pull_request = lambda repo, number, body: None

        ctx = self.release("patch")

        self.assertEqual(ctx.pull_request, "https://host/pr/1")
        self.assertEqual(len(host.prs), 1)
        self.assertEqual(run(self.origin, "rev-parse", "main^2"), left)
        self.assertEqual(host.releases, ["v0.3.2"])

    def test_a_rerun_on_a_worker_clone_continues_the_release_branch(self):
        left = self.leave_release_branch()
        run(
            self.repo,
            "config",
            "remote.origin.fetch",
            "+refs/heads/main:refs/remotes/origin/main",
        )

        ctx = self.release("patch")

        self.assertEqual(ctx.next_version, "0.3.2")
        self.assertEqual(run(self.origin, "rev-parse", "main^2"), left)
        self.assertEqual(
            run(self.origin, "rev-parse", "v0.3.2^{commit}"),
            run(self.origin, "rev-parse", "main"),
        )
        self.assertEqual(self.host.releases, ["v0.3.2"])

    def test_a_deletion_the_host_refuses_once_is_asked_again(self):
        answers = [ProviderError("502 bad gateway"), None]
        deleted = []

        def flaky(branch):
            outcome = answers.pop(0)

            if outcome:
                raise outcome

            deleted.append(branch)

        self.host.delete_branch = flaky

        with mock.patch.object(landing, "DROP_WAIT", 0):
            ctx = self.release("patch")

        self.assertEqual(deleted, ["release/0.3.2"])
        self.assertEqual(ctx.warnings, [])

    def test_a_refused_deletion_outside_the_platform_still_publishes(self):
        def refuse(branch):
            raise subprocess.CalledProcessError(1, ["gh"], stderr="rule violation")

        self.host.delete_branch = refuse

        with mock.patch.object(landing, "DROP_WAIT", 0):
            ctx = self.release("patch")

        self.assertEqual(ctx.next_version, "0.3.2")
        self.assertIn("v0.3.2", run(self.origin, "tag"))
        self.assertEqual(self.host.releases, ["v0.3.2"])
        self.assertEqual(Repository(self.repo).branch, "main")

    def test_a_base_held_by_another_worktree_still_publishes_the_release(self):
        published = []

        def hold_main(ctx, tag, notes, **_):
            published.append(tag)
            run(self.repo, "worktree", "add", "-q", str(self.tmp_path / "held"), "main")

            return ReleaseRef(id=tag, tag=tag, url="")

        self.host.create_release = hold_main
        ctx = self.release("patch")

        self.assertEqual(ctx.next_version, "0.3.2")
        self.assertEqual(published, ["v0.3.2"])
        self.assertIn("v0.3.2", run(self.origin, "tag"))

    def test_a_release_branch_holding_another_bump_is_refused(self):
        run(self.repo, "checkout", "-qb", "release/0.3.2")
        (self.repo / "LAST_VERSION").write_text("9.9.9\n", encoding="utf-8")
        run(self.repo, "commit", "-qam", "chore(release): 9.9.9")
        run(self.repo, "push", "-q", "origin", "release/0.3.2")
        run(self.repo, "checkout", "-q", "main")
        run(self.repo, "branch", "-D", "release/0.3.2")
        before = run(self.origin, "rev-parse", "main")

        with self.assertRaisesRegex(
            ReleaseError, "does not hold this release.*LAST_VERSION"
        ):
            self.release("patch")

        self.assertEqual(run(self.origin, "rev-parse", "main"), before)
        self.assertEqual(Repository(self.repo).branch, "main")
        self.assertEqual(run(self.repo, "status", "--porcelain"), "")
        self.assertEqual(self.host.prs, [])

    def test_main_without_a_host_is_refused(self):
        with self.assertRaisesRegex(ReleaseError, "source_host"):
            releasing.release(Config(), "patch", self.repo)

        self.assertEqual(Repository(self.repo).branch, "main")

    def test_a_dry_run_lists_every_step(self):
        ctx = releasing.release(self.hosted(), "patch", self.repo, dry_run=True)

        self.assertIn(
            "create release/0.3.2 from main with the version bump and changelog, or continue from it when an earlier run left it with the same bump",
            ctx.steps,
        )
        self.assertIn(
            "merge it into main with the method git-flow gives release/0.3.2", ctx.steps
        )
        self.assertEqual(self.host.prs, [])

    def test_rc_off_main_and_increments(self):
        run(self.repo, "checkout", "-qb", "feature/1")

        self.assertEqual(self.release("patch").next_version, "0.3.2-rc.1")

        run(self.repo, "commit", "-q", "--allow-empty", "-m", "fix: y")
        self.assertEqual(self.release("patch").next_version, "0.3.2-rc.2")

    def test_existing_tag_refused_before_writing(self):
        run(self.repo, "tag", "v0.3.2")
        before = run(self.repo, "rev-parse", "HEAD")

        with self.assertRaisesRegex(ReleaseError, "already exists"):
            self.release("patch")

        self.assertEqual(run(self.repo, "rev-parse", "HEAD"), before)
        self.assertEqual(
            (self.repo / "LAST_VERSION").read_text(encoding="utf-8"), "0.3.1\n"
        )
        self.assertFalse((self.repo / "CHANGELOG.md").exists())

    def test_same_version_refused(self):
        run(self.repo, "tag", "-d", "v0.3.1")
        run(self.repo, "tag", "v0.1.0")

        with self.assertRaisesRegex(ReleaseError, "already the current version"):
            self.release("0.3.1")

    def test_a_repository_without_tags_starts_at_zero(self):
        run(self.repo, "tag", "-d", "v0.3.1")

        self.assertEqual(self.release("patch").next_version, "0.0.1")
        self.assertEqual(
            (self.repo / "LAST_VERSION").read_text(encoding="utf-8"), "0.0.1\n"
        )


class ComponentTest(ReleaseCase):
    def setUp(self):
        super().setUp()
        (self.repo / "platform.toml").write_text(
            '[project]\nname = "x"\n\n[components.web]\npath = "apps/web"\n',
            encoding="utf-8",
        )
        web = self.repo / "apps" / "web"
        web.mkdir(parents=True)
        (web / "LAST_VERSION").write_text("0.1.0\n", encoding="utf-8")
        (web / "package.json").write_text(
            '{\n  "name": "web",\n  "version": "0.1.0"\n}\n', encoding="utf-8"
        )
        run(self.repo, "add", "-A")
        run(self.repo, "commit", "-qm", "feat(web): scaffold")
        run(self.repo, "tag", "web/v0.1.0")
        (web / "page.tsx").write_text("x", encoding="utf-8")
        run(self.repo, "add", "-A")
        run(self.repo, "commit", "-qm", "feat(web): page")
        (self.repo / "lib.py").write_text("x", encoding="utf-8")
        run(self.repo, "add", "-A")
        run(self.repo, "commit", "-qm", "fix(core): lib")
        self.config = self.hosted(Config.from_toml(self.repo / "platform.toml"))

    def test_component_has_own_version_tag_and_changelog(self):
        ctx = releasing.release(self.config, "minor", self.repo, component="web")

        self.assertEqual(ctx.next_version, "0.2.0")
        self.assertIn("web/v0.2.0", Repository(self.repo).tags())
        self.assertEqual(
            (self.repo / "apps/web/LAST_VERSION").read_text(encoding="utf-8").strip(),
            "0.2.0",
        )
        self.assertEqual(
            (self.repo / "LAST_VERSION").read_text(encoding="utf-8").strip(), "0.3.1"
        )
        self.assertIn(
            '"version": "0.2.0"',
            (self.repo / "apps/web/package.json").read_text(encoding="utf-8"),
        )
        self.assertIn("page", ctx.changelog)
        self.assertNotIn("lib", ctx.changelog)
        self.assertTrue((self.repo / "apps/web/CHANGELOG.md").exists())
        self.assertFalse((self.repo / "CHANGELOG.md").exists())
        self.assertEqual(
            run(self.repo, "log", "-1", "--format=%s", "HEAD^2"),
            "chore(release): web 0.2.0",
        )
        self.assertEqual(self.host.prs[0]["head"], "release/web-0.2.0")

    def test_root_release_excludes_component_commits(self):
        ctx = releasing.release(self.config, "patch", self.repo)

        self.assertEqual(ctx.next_version, "0.3.2")
        self.assertIn("v0.3.2", Repository(self.repo).tags())
        self.assertIn("lib", ctx.changelog)
        self.assertNotIn("page", ctx.changelog)
        self.assertEqual(
            (self.repo / "apps/web/LAST_VERSION").read_text(encoding="utf-8").strip(),
            "0.1.0",
        )

    def test_component_rc_counts_only_its_own_tags(self):
        run(self.repo, "checkout", "-qb", "feature/2")
        run(self.repo, "tag", "v0.3.2-rc.1")

        ctx = releasing.release(self.config, "patch", self.repo, component="web")

        self.assertEqual(ctx.next_version, "0.1.1-rc.1")
        self.assertIn("web/v0.1.1-rc.1", Repository(self.repo).tags())

    def test_unknown_component(self):
        with self.assertRaisesRegex(ReleaseError, "unknown component: api"):
            releasing.release(self.config, "patch", self.repo, component="api")


class FailureTest(ReleaseCase):
    def setUp(self):
        super().setUp()
        run(self.repo, "checkout", "-qb", "feature/1")
        self.releaser = releasing.Releaser(Config(), Repository(self.repo))
        self.before = run(self.repo, "rev-parse", "HEAD")

    def refused(self, step: str, stderr: str) -> subprocess.CalledProcessError:
        return subprocess.CalledProcessError(1, ["git", step], stderr=stderr)

    def test_a_failed_commit_undoes_the_writes_and_keeps_the_cause(self):
        cause = self.refused("commit", "hook said no")

        with (
            mock.patch.object(self.releaser.repo, "commit", side_effect=cause),
            self.assertRaisesRegex(ReleaseError, "hook said no") as caught,
        ):
            self.releaser.release("patch")

        self.assertIs(caught.exception.__cause__, cause)
        self.assertEqual(
            (self.repo / "LAST_VERSION").read_text(encoding="utf-8"), "0.3.1\n"
        )
        self.assertFalse((self.repo / "CHANGELOG.md").exists())

    def test_a_failed_push_drops_the_tag_and_the_commit(self):
        cause = self.refused("push", "rejected")

        with (
            mock.patch.object(self.releaser.repo, "push", side_effect=cause),
            self.assertRaisesRegex(ReleaseError, "nothing was published") as caught,
        ):
            self.releaser.release("patch")

        self.assertIs(caught.exception.__cause__, cause)
        self.assertNotIn("v0.3.2-rc.1", Repository(self.repo).tags())
        self.assertEqual(run(self.repo, "rev-parse", "HEAD"), self.before)

    def test_an_unexpected_error_is_not_disguised_as_a_release_error(self):
        with (
            mock.patch.object(
                self.releaser.repo, "push", side_effect=RuntimeError("bug")
            ),
            self.assertRaisesRegex(RuntimeError, "bug"),
        ):
            self.releaser.release("patch")


class BehindStableTest(ReleaseCase):
    def setUp(self):
        super().setUp()
        run(self.repo, "checkout", "-qb", "develop")
        run(self.repo, "push", "-q", "origin", "develop")
        run(self.repo, "checkout", "-q", "main")
        (self.repo / "fix.txt").write_text("fixed\n", encoding="utf-8")
        run(self.repo, "add", "fix.txt")
        run(self.repo, "commit", "-qm", "fix(auth): expiry")
        run(self.repo, "push", "-q", "origin", "main:hotfix/1")
        run(self.origin, "update-ref", "refs/heads/main", "refs/heads/hotfix/1")
        run(self.repo, "checkout", "-q", "develop")
        self.releaser = releasing.Releaser(Config(), Repository(self.repo))

    def test_a_release_from_develop_missing_a_hotfix_is_refused(self):
        with self.assertRaises(BehindError) as raised:
            self.releaser.plan("patch")

        self.assertEqual(
            [m.subject for m in raised.exception.missing], ["fix(auth): expiry"]
        )
        self.assertIn("Sync develop", str(raised.exception))

    def test_a_develop_that_merged_main_back_is_released(self):
        run(self.repo, "merge", "-q", "--no-ff", "-m", "Merge main", "main")

        self.assertEqual(self.releaser.plan("patch").next, "0.3.2-rc.1")


class OpenPromotionTest(ReleaseCase):
    def promotion(self, head: str, state: str = "open") -> PullRequestRow:
        return PullRequestRow(
            number=1285,
            title=head,
            url=None,
            author=None,
            head=head,
            base="main",
            state=state,
            draft=False,
            created_at=None,
            updated_at=None,
            merged_at=None,
            source="github",
        )

    def test_an_open_promotion_into_main_refuses_before_anything_is_written(self):
        rows = [self.promotion("release/promote-0.3.0")]
        self.host.open_pull_requests = lambda repo, base: rows

        with self.assertRaisesRegex(ReleaseError, "#1285 release/promote-0.3.0"):
            self.release("patch")

        self.assertEqual(self.host.prs, [])
        self.assertNotIn("v0.3.2", Repository(self.repo).tags())

    def test_a_merged_promotion_does_not_refuse(self):
        rows = [self.promotion("release/promote-0.3.0", state="merged")]
        self.host.open_pull_requests = lambda repo, base: rows

        self.assertEqual(self.release("patch").next_version, "0.3.2")
