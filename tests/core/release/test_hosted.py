"""action_platform.core.release.hosted — a release cut through the code host's API, without a clone."""

from __future__ import annotations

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
from action_platform.core.exception import BranchProtected, ProviderError, ReleaseError
from action_platform.core.flow.gitflow import Missing
from action_platform.core.flow.hosted.remote import RemoteRefs
from action_platform.core.flow.sync import BehindError
from action_platform.core.release import landing
from action_platform.core.release.hosted import Head, HostReleaser
from action_platform.core.repo_view import LocalView
from action_platform.testing.fixtures import TempCase


def row(subject: str) -> CommitRow:
    return CommitRow(sha=subject, subject=subject, author=None, date=None)


class Reader:
    def __init__(self) -> None:
        self.compared: list[tuple] = []
        self.left: dict[str, str] = {}

    def file(self, repo, ref, path):
        return self.left.get(path) if ref == "left-sha" else None

    def compare(self, repo, base, head):
        self.compared.append((base, head))

        return [row("feat: b"), row("fix: a")]

    def commits(self, repo, ref, limit=50, path=None):
        return [row("feat: first")]


def state(checks="success", head="release/1.2.4"):
    return PullRequestState(
        number=7,
        url="https://host/pr/7",
        head=head,
        base="main",
        sha="new-sha",
        state="open",
        draft=False,
        checks=checks,
        reviews=None,
    )


class Host:
    repo = "acme/x"

    def __init__(
        self,
        protected: bool = False,
        rules: list[str] | None = None,
        checks: str = "success",
    ) -> None:
        self.protected = protected
        self.rules = rules or []
        self.checks = checks
        self.written: list[tuple] = []
        self.tags: list[tuple] = []
        self.releases: list[dict] = []
        self.prs: list[dict] = []
        self.merged: list[tuple] = []
        self.deleted: list[str] = []
        self.bodies: list[str] = []
        self.reader = Reader()

    def merge_rules(self, branch):
        return self.rules

    def pull_request(self, repo, number):
        return state(self.checks)

    def merge_pull_request(self, repo, number, method, sha):
        self.merged.append((number, method, sha))

        return MergeRef(number=number, sha="merge-sha")

    def delete_branch(self, branch):
        self.deleted.append(branch)

    def commits(self, repo, ref, limit=50, path=None):
        return self.reader.commits(repo, ref, limit, path)

    def compare(self, repo, base, head):
        return []

    def file(self, repo, ref, path):
        return None

    def listing(self, repo, ref, path):
        return []

    def tags(self, repo):
        return []

    def commit_files(
        self, branch, parent, message, files, added=frozenset(), create=False
    ):
        if self.protected and not create:
            raise BranchProtected(f"{branch} is protected")

        self.written.append((branch, parent, message, dict(files), added, create))

        return "new-sha"

    def tag_commit(self, tag, sha, message):
        self.tags.append((tag, sha))

    def create_release(
        self, ctx, tag, notes, prerelease=False, name=None, latest=True, **_
    ):
        self.releases.append({"tag": tag, "notes": notes, "prerelease": prerelease})

        return ReleaseRef(id=tag, tag=tag, url="")

    def open_pr(self, ctx, base, head, title, body, draft=False):
        self.prs.append({"base": base, "head": head, "title": title})
        self.bodies.append(body)

        return PRRef(number=7, url="https://host/pr/7")


class HostReleaserTest(TempCase):
    def setUp(self):
        super().setUp()
        (self.tmp_path / "LAST_VERSION").write_text("1.2.3\n", encoding="utf-8")
        (self.tmp_path / "pyproject.toml").write_text(
            '[project]\nname = "x"\nversion = "1.2.3"\n', encoding="utf-8"
        )

    def releaser(
        self,
        host: Host,
        tags=None,
        branch="main",
        components=None,
        refs=None,
        project=None,
        behind=None,
    ):
        data = {"components": components} if components else {}
        config = Config.from_dict({**data, "project": project or {}})
        config.source_host = host

        return HostReleaser(
            config,
            host,
            host.reader,
            "acme/x",
            Head(
                branch,
                "head-sha",
                {"v1.2.3": "tag-sha"} if tags is None else tags,
                refs,
            ),
            LocalView(self.tmp_path),
            behind,
        )

    def test_plan_reads_the_version_and_the_commits_since_the_last_tag(self):
        host = Host()
        plan = self.releaser(host).plan("minor")

        self.assertEqual(
            (plan.current, plan.next, plan.tag), ("1.2.3", "1.3.0", "v1.3.0")
        )
        self.assertEqual(host.reader.compared, [("tag-sha", "head-sha")])
        self.assertIn("b", plan.changelog)
        self.assertFalse(plan.prerelease)

    def test_a_repository_never_tagged_starts_from_zero(self):
        plan = self.releaser(Host(), tags={}).plan("patch")

        self.assertEqual((plan.current, plan.next), ("0.0.0", "0.0.1"))
        self.assertEqual(plan.commits, ["feat: first"])

    def test_a_tag_already_on_the_remote_is_refused(self):
        with self.assertRaisesRegex(ReleaseError, "already exists"):
            self.releaser(Host(), tags={"v1.2.3": "a", "v1.2.4": "b"}).plan("1.2.4")

    def test_an_open_branch_gets_the_commit_tag_and_release_directly(self):
        host = Host()
        ctx = self.releaser(host, branch="feature/1").release("patch", dry_run=False)

        branch, parent, message, files, added, create = host.written[0]
        self.assertEqual(
            (branch, parent, message, create),
            ("feature/1", "head-sha", "chore(release): 1.2.4-rc.1", False),
        )
        self.assertEqual(files["LAST_VERSION"], "1.2.4-rc.1\n")
        self.assertTrue(files["CHANGELOG.md"].startswith("# Changelog"))
        self.assertEqual(added, frozenset({"CHANGELOG.md"}))
        self.assertEqual(host.tags, [("v1.2.4-rc.1", "new-sha")])
        self.assertEqual(host.releases[0]["tag"], "v1.2.4-rc.1")
        self.assertEqual((host.prs, host.merged), ([], []))
        self.assertEqual(ctx.next_version, "1.2.4-rc.1")

    def test_main_is_reached_through_a_merged_pull_request(self):
        host = Host()
        releaser = self.releaser(host)
        ctx = releaser.release("patch", dry_run=False)

        branch, parent, message, files, _, create = host.written[0]
        self.assertEqual((branch, parent, create), ("release/1.2.4", "head-sha", True))
        self.assertEqual(files["LAST_VERSION"], "1.2.4\n")
        self.assertIn('version = "1.2.4"', files["pyproject.toml"])
        self.assertNotIn("main", [w[0] for w in host.written])
        self.assertEqual(
            host.prs,
            [{"base": "main", "head": "release/1.2.4", "title": message}],
        )
        self.assertEqual(host.merged, [(7, "merge", "new-sha")])
        self.assertEqual(host.tags, [("v1.2.4", "merge-sha")])
        self.assertEqual(host.releases[0]["tag"], "v1.2.4")
        self.assertEqual(host.deleted, ["release/1.2.4"])
        self.assertEqual(releaser.pull_request, "https://host/pr/7")
        self.assertEqual(ctx.pull_request, "https://host/pr/7")

    def test_the_release_branch_is_deleted_only_after_the_tag_and_release(self):
        host = Host()
        events: list[str] = []
        host.tag_commit = lambda tag, sha, message: events.append(f"tag {tag}")
        host.create_release = lambda ctx, tag, notes, **_: (
            events.append(f"release {tag}"),
            ReleaseRef(id=tag, tag=tag, url=""),
        )[1]
        host.delete_branch = lambda branch: events.append(f"delete {branch}")
        self.releaser(host).release("patch", dry_run=False)

        self.assertEqual(
            events, ["tag v1.2.4", "release v1.2.4", "delete release/1.2.4"]
        )

    def test_a_refused_deletion_leaves_the_release_merged_and_tagged(self):
        host = Host()

        def refuse(branch):
            raise ProviderError("403 Repository rule violations found")

        host.delete_branch = refuse

        with mock.patch.object(landing, "DROP_WAIT", 0):
            ctx = self.releaser(host).release("patch", dry_run=False)

        self.assertEqual(host.tags, [("v1.2.4", "merge-sha")])
        self.assertEqual(host.releases[0]["tag"], "v1.2.4")
        self.assertEqual(ctx.next_version, "1.2.4")
        self.assertEqual(len(ctx.warnings), 1)
        self.assertIn("release/1.2.4", ctx.warnings[0])
        self.assertIn("403 Repository rule violations found", ctx.warnings[0])

    def test_an_app_without_ci_lands_the_release_with_no_check_reported(self):
        host = Host(checks=None)
        self.releaser(host, project={"ci": "none"}).release("patch", dry_run=False)

        self.assertEqual(host.merged, [(7, "merge", "new-sha")])
        self.assertEqual(host.tags, [("v1.2.4", "merge-sha")])

    def test_rules_the_platform_cannot_meet_are_refused_before_writing(self):
        host = Host(rules=["1 approving review(s)"])

        with self.assertRaisesRegex(ReleaseError, "1 approving review"):
            self.releaser(host).release("patch", dry_run=False)

        self.assertEqual((host.written, host.prs, host.tags), ([], [], []))

    def test_a_failed_required_check_publishes_nothing(self):
        host = Host(checks="failure")

        with self.assertRaisesRegex(ReleaseError, "CI failed"):
            self.releaser(host).release("patch", dry_run=False)

        self.assertEqual((host.merged, host.tags, host.releases), ([], [], []))

    def test_a_host_refusing_an_open_branch_is_reported(self):
        host = Host(protected=True)

        with self.assertRaisesRegex(ReleaseError, "refuses a direct commit"):
            self.releaser(host, branch="feature/1").release("patch", dry_run=False)

        self.assertEqual((host.tags, host.prs), ([], []))

    def left(self, host: Host, version: str = "1.2.4"):
        host.reader.left = {
            "LAST_VERSION": f"{version}\n",
            "pyproject.toml": f'[project]\nname = "x"\nversion = "{version}"\n',
            "CHANGELOG.md": f"# Changelog\n\n## v{version}\n",
        }

        return RemoteRefs(
            branches={"main": "head-sha", "release/1.2.4": "left-sha"},
            default_branch="main",
        )

    def test_a_resumed_release_continues_from_the_branch_an_earlier_run_left(self):
        host = Host()
        ctx = self.releaser(host, refs=self.left(host)).release("patch", dry_run=False)

        self.assertEqual(host.written, [])
        self.assertEqual(host.prs[0]["head"], "release/1.2.4")
        self.assertEqual(host.merged, [(7, "merge", "new-sha")])
        self.assertEqual(host.tags, [("v1.2.4", "merge-sha")])
        self.assertEqual(ctx.pull_request, "https://host/pr/7")

    def test_a_branch_left_with_another_bump_is_refused(self):
        host = Host()
        refs = self.left(host, version="9.9.9")

        with self.assertRaisesRegex(ReleaseError, "does not hold this release"):
            self.releaser(host, refs=refs).release("patch", dry_run=False)

        self.assertEqual((host.written, host.prs, host.tags), ([], [], []))

    def test_a_dry_run_lists_every_step(self):
        ctx = self.releaser(Host()).release("patch", dry_run=True)

        self.assertIn("open a pull request release/1.2.4 → main", ctx.steps)
        self.assertIn("wait for its checks to pass", ctx.steps)
        self.assertEqual(
            ctx.steps[-2], "tag the merge commit v1.2.4 and publish the release"
        )

    def test_a_dry_run_with_commits_since_the_tag_does_not_warn(self):
        ctx = self.releaser(Host()).release("patch", dry_run=True)

        self.assertEqual(ctx.warnings, [])

    def test_a_dry_run_with_no_commits_since_the_tag_warns_and_points_to_the_tag(self):
        host = Host()
        host.reader.compare = lambda repo, base, head: []

        ctx = self.releaser(host).release("patch", dry_run=True)

        self.assertEqual(len(ctx.warnings), 1)
        self.assertIn("no commits since the last tag v1.2.3", ctx.warnings[0])
        self.assertIn("deploy v1.2.3 to a test scope", ctx.warnings[0])

    def test_a_dry_run_writes_nothing(self):
        host = Host()
        ctx = self.releaser(host).release("patch", dry_run=True)

        self.assertEqual(ctx.next_version, "1.2.4")
        self.assertEqual((host.written, host.tags, host.releases), ([], [], []))

    def test_a_repository_with_components_is_left_to_a_checkout(self):
        with self.assertRaisesRegex(ReleaseError, "components"):
            self.releaser(Host(), components={"api": {"path": "api"}}).plan("patch")

    def test_a_written_body_heads_the_pull_request_and_the_release_not_the_changelog(
        self,
    ):
        host = Host()
        seen = []

        def describe(plan):
            seen.append((plan.tag, plan.since))

            return "## Better login"

        self.releaser(host).release("patch", dry_run=False, describe=describe)

        self.assertEqual(seen, [("v1.2.4", "v1.2.3")])
        changelog = host.written[0][3]["CHANGELOG.md"]
        self.assertNotIn("Better login", changelog)
        for shown in (host.bodies[0], host.releases[0]["notes"]):
            self.assertTrue(shown.startswith("## Better login"))
            self.assertIn("### Features\n- b", shown.split("---", 1)[1])

    def test_without_a_body_the_release_shows_the_changelog(self):
        host = Host()
        self.releaser(host).release("patch", dry_run=False, describe=lambda plan: None)

        self.assertEqual(host.bodies[0], host.releases[0]["notes"])
        self.assertTrue(host.releases[0]["notes"].startswith("## v1.2.4"))

    def test_a_dry_run_never_asks_for_a_body(self):
        called = []
        self.releaser(Host()).release(
            "patch", dry_run=True, describe=lambda plan: called.append(plan)
        )

        self.assertEqual(called, [])


class BehindStableTest(HostReleaserTest):
    REFS = RemoteRefs(branches={"main": "m", "develop": "d"})

    def test_a_release_from_develop_missing_a_hotfix_is_refused(self):
        asked = []

        def behind(base, stable):
            asked.append((base, stable))

            return [Missing("abc1234", "fix(auth): expiry")]

        releaser = self.releaser(
            Host(), branch="develop", refs=self.REFS, behind=behind
        )

        with self.assertRaisesRegex(BehindError, "fix\\(auth\\): expiry"):
            releaser.plan("patch")

        self.assertEqual(asked, [("develop", "main")])

    def test_without_behind_the_compare_less_merges_answers(self):
        host = Host()
        releaser = self.releaser(host, branch="develop", refs=self.REFS)

        with self.assertRaises(BehindError) as raised:
            releaser.plan("patch")

        self.assertEqual(
            [m.subject for m in raised.exception.missing], ["fix: a", "feat: b"]
        )

    def test_the_stable_branch_itself_is_not_guarded(self):
        releaser = self.releaser(
            Host(),
            branch="main",
            refs=self.REFS,
            behind=lambda b, s: [Missing("x", "y")],
        )

        self.assertEqual(releaser.plan("patch").next, "1.2.4")


def pr(number, head, base="main", state="open"):
    return PullRequestRow(
        number=number,
        title=head,
        url=None,
        author=None,
        head=head,
        base=base,
        state=state,
        draft=False,
        created_at=None,
        updated_at=None,
        merged_at=None,
        source="github",
    )


class ListingHost(Host):
    def __init__(self, rows, **kwargs) -> None:
        super().__init__(**kwargs)
        self.rows = rows
        self.asked: list[str] = []

    def open_pull_requests(self, repo, base):
        self.asked.append(base)

        return self.rows


class OpenPromotionTest(HostReleaserTest):
    def test_an_open_promotion_into_main_refuses_the_release(self):
        host = ListingHost([pr(1285, "release/promote-0.91.2")])

        with self.assertRaisesRegex(ReleaseError, "#1285 release/promote-0.91.2"):
            self.releaser(host).plan("patch")

        self.assertEqual(host.asked, ["main"])

    def test_develop_and_hotfix_heads_count_as_promotions(self):
        host = ListingHost([pr(3, "develop"), pr(4, "hotfix/9")])

        with self.assertRaisesRegex(ReleaseError, "2 promotion pull request"):
            self.releaser(host).plan("patch")

    def test_the_release_branch_itself_and_other_prs_do_not_refuse(self):
        host = ListingHost(
            [
                pr(7, "release/1.2.4"),
                pr(8, "feature/2"),
                pr(9, "release/promote-1.2.2", state="merged"),
                pr(10, "chore/sync-main-1.2.3", base="develop"),
            ],
            protected=True,
        )

        self.assertEqual(self.releaser(host).plan("patch").next, "1.2.4")

    def test_a_prerelease_branch_is_not_checked(self):
        host = ListingHost([pr(1, "release/promote-1.2.2")])

        self.assertEqual(
            self.releaser(host, branch="feature/1").plan("patch").next, "1.2.4-rc.1"
        )
