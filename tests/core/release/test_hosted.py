"""action_platform.core.release.hosted — a release cut through the code host's API, without a clone."""

from __future__ import annotations

from action_platform.core.config import Config
from action_platform.core.context import CommitRow, PRRef, ReleaseRef
from action_platform.core.exception import BranchProtected, ReleaseError
from action_platform.core.release.hosted import Head, HostReleaser
from action_platform.core.repo_view import LocalView
from action_platform.testing.fixtures import TempCase


def row(subject: str) -> CommitRow:
    return CommitRow(sha=subject, subject=subject, author=None, date=None)


class Reader:
    def __init__(self) -> None:
        self.compared: list[tuple] = []

    def compare(self, repo, base, head):
        self.compared.append((base, head))

        return [row("feat: b"), row("fix: a")]

    def commits(self, repo, ref, limit=50, path=None):
        return [row("feat: first")]


class Host:
    def __init__(self, protected: bool = False) -> None:
        self.protected = protected
        self.written: list[tuple] = []
        self.tags: list[tuple] = []
        self.releases: list[dict] = []
        self.prs: list[dict] = []
        self.reader = Reader()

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

        return PRRef(number=7, url="https://host/pr/7")


class HostReleaserTest(TempCase):
    def setUp(self):
        super().setUp()
        (self.tmp_path / "LAST_VERSION").write_text("1.2.3\n", encoding="utf-8")
        (self.tmp_path / "pyproject.toml").write_text(
            '[project]\nname = "x"\nversion = "1.2.3"\n', encoding="utf-8"
        )

    def releaser(self, host: Host, tags=None, branch="main", components=None):
        config = Config.from_dict({"components": components} if components else {})
        config.source_host = host

        return HostReleaser(
            config,
            host,
            host.reader,
            "acme/x",
            Head(branch, "head-sha", {"v1.2.3": "tag-sha"} if tags is None else tags),
            LocalView(self.tmp_path),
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

    def test_apply_commits_the_version_files_tags_and_publishes(self):
        host = Host()
        ctx = self.releaser(host).release("patch", dry_run=False)

        branch, parent, message, files, added, create = host.written[0]
        self.assertEqual(
            (branch, parent, message, create),
            ("main", "head-sha", "chore(release): 1.2.4", False),
        )
        self.assertEqual(files["LAST_VERSION"], "1.2.4\n")
        self.assertIn('version = "1.2.4"', files["pyproject.toml"])
        self.assertTrue(files["CHANGELOG.md"].startswith("# Changelog"))
        self.assertEqual(added, frozenset({"CHANGELOG.md"}))
        self.assertEqual(host.tags, [("v1.2.4", "new-sha")])
        self.assertEqual(host.releases[0]["tag"], "v1.2.4")
        self.assertEqual(ctx.next_version, "1.2.4")

    def test_a_protected_branch_gets_a_release_branch_and_a_pull_request(self):
        host = Host(protected=True)
        releaser = self.releaser(host)
        releaser.release("patch", dry_run=False)

        self.assertEqual(host.written[0][0], "release/1.2.4")
        self.assertTrue(host.written[0][5])
        self.assertEqual(
            host.prs,
            [
                {
                    "base": "main",
                    "head": "release/1.2.4",
                    "title": "chore(release): 1.2.4",
                }
            ],
        )
        self.assertEqual(host.tags, [("v1.2.4", "new-sha")])
        self.assertEqual(releaser.pull_request, "https://host/pr/7")

    def test_a_dry_run_writes_nothing(self):
        host = Host()
        ctx = self.releaser(host).release("patch", dry_run=True)

        self.assertEqual(ctx.next_version, "1.2.4")
        self.assertEqual((host.written, host.tags, host.releases), ([], [], []))

    def test_a_repository_with_components_is_left_to_a_checkout(self):
        with self.assertRaisesRegex(ReleaseError, "components"):
            self.releaser(Host(), components={"api": {"path": "api"}}).plan("patch")
