"""action_platform.core.flow.sync — the commits of the stable branch develop lacks, by content and patch-id, and the refusal a release from develop gets."""

from __future__ import annotations

from action_platform.core.context import CommitRow
from action_platform.core.flow.gitflow import Missing
from action_platform.core.flow.local.repository import Repository
from action_platform.core.flow.sync import (
    BehindError,
    behind,
    behind_through,
    conflicts,
    guard,
    listed,
    refusal,
    stable_of,
    survey_through,
)
from tests.support import TempCase, git

LINES = "".join(f"line{i}\n" for i in range(30))


class BehindCase(TempCase):
    def setUp(self):
        super().setUp()
        self.root = self.tmp_path / "repo"
        self.root.mkdir()
        git(self.root, "init", "-q", "-b", "main")
        (self.root / "a.txt").write_text(LINES, encoding="utf-8")
        (self.root / "b.txt").write_text("b\n", encoding="utf-8")
        git(self.root, "add", "-A")
        git(self.root, "commit", "-qm", "chore: bootstrap")
        git(self.root, "branch", "develop")
        self.repo = Repository(self.root)

    def edit(self, old: str, new: str, message: str, path: str = "a.txt") -> str:
        file = self.root / path
        file.write_text(
            file.read_text(encoding="utf-8").replace(old, new), encoding="utf-8"
        )
        git(self.root, "commit", "-qam", message)

        return git(self.root, "rev-parse", "HEAD")

    def on(self, branch: str) -> None:
        git(self.root, "checkout", "-q", branch)

    def subjects(self) -> list[str]:
        return [m.subject for m in behind(self.repo, "develop", "main")]


class BehindTest(BehindCase):
    def test_a_hotfix_only_on_main_is_missing(self):
        self.edit("line5", "LINE5", "fix(auth): expiry")
        self.on("develop")
        self.edit("b", "bb", "feat: b", "b.txt")

        self.assertEqual(self.subjects(), ["fix(auth): expiry"])

    def test_a_cherry_picked_hotfix_is_not_missing(self):
        sha = self.edit("line5", "LINE5", "fix(auth): expiry")
        self.on("develop")
        self.edit("b", "bb", "feat: b", "b.txt")
        git(self.root, "cherry-pick", sha)

        self.assertEqual(self.subjects(), [])

    def test_a_squashed_hotfix_merged_into_develop_by_its_branch_is_not_missing(self):
        git(self.root, "checkout", "-q", "-b", "hotfix/1", "main")
        self.edit("line5", "LINE5", "fix: five")
        self.edit("line20", "LINE20", "fix: twenty")
        self.on("main")
        git(self.root, "merge", "--squash", "hotfix/1")
        git(self.root, "commit", "-qm", "fix: hotfix (#1)")
        self.on("develop")
        self.edit("b", "bb", "feat: b", "b.txt")
        git(self.root, "merge", "-q", "--no-ff", "-m", "Merge hotfix/1", "hotfix/1")

        self.assertEqual(self.subjects(), [])

    def test_a_change_develop_already_holds_in_other_commits_is_not_missing(self):
        self.edit("line5", "LINE5", "fix: squashed on main")
        self.on("develop")
        self.edit("line5", "LINE5", "fix: five")
        self.edit("line6", "LINE6", "feat: six")

        self.assertEqual(self.subjects(), [])

    def test_a_synced_develop_is_not_behind(self):
        self.edit("line5", "LINE5", "fix: five")
        self.on("develop")
        self.edit("b", "bb", "feat: b", "b.txt")
        git(self.root, "merge", "-q", "--no-ff", "-m", "Merge main", "main")

        self.assertEqual(self.subjects(), [])

    def test_a_release_commit_without_content_is_not_missing(self):
        git(self.root, "commit", "-q", "--allow-empty", "-m", "chore(release): 1.0.0")

        self.assertEqual(self.subjects(), [])

    def test_a_promotion_merge_of_develop_into_main_is_not_missing(self):
        self.on("develop")
        self.edit("b", "bb", "feat: b", "b.txt")
        self.on("main")
        git(self.root, "merge", "-q", "--no-ff", "-m", "Merge develop", "develop")

        self.assertEqual(self.subjects(), [])

    def test_the_missing_commits_come_oldest_first(self):
        self.edit("line5", "LINE5", "fix: one")
        self.edit("line9", "LINE9", "fix: two")

        self.assertEqual(self.subjects(), ["fix: one", "fix: two"])


class GuardTest(BehindCase):
    def test_a_release_from_develop_is_refused_with_the_missing_commits(self):
        self.edit("line5", "LINE5", "fix(auth): expiry")

        with self.assertRaises(BehindError) as raised:
            guard(self.repo, "develop", "main", ("develop", "main"))

        self.assertEqual(
            [m.subject for m in raised.exception.missing], ["fix(auth): expiry"]
        )
        self.assertIn("develop is missing 1 commit(s) of main", str(raised.exception))
        self.assertIn("fix(auth): expiry", str(raised.exception))
        self.assertIn("Sync develop", str(raised.exception))

    def test_a_synced_develop_passes(self):
        guard(self.repo, "develop", "main", ("develop", "main"))


class RefusalTest(TempCase):
    def test_a_long_list_is_cut_and_a_pending_sync_replaces_the_advice(self):
        text = refusal(
            "develop",
            "main",
            [Missing(f"{i:07d}", f"fix: {i}") for i in range(25)],
            "Merge the sync pull request #9.",
        )

        self.assertIn("… and 5 more", text)
        self.assertTrue(text.endswith("Merge the sync pull request #9."))


class Reader:
    def __init__(self, rows):
        self.rows = rows

    def compare(self, repo, base, head):
        return self.rows


class ListedTest(TempCase):
    def test_merge_commits_are_left_out_and_the_oldest_comes_first(self):
        rows = [
            CommitRow("3", "fix: b", None, None),
            CommitRow("2", "Merge pull request #2", None, None),
            CommitRow("1", "fix: a", None, None),
        ]

        self.assertEqual(
            [m.subject for m in listed(Reader(rows), "acme/x", "develop", "main")],
            ["fix: a", "fix: b"],
        )

    def test_nothing_listed_answers_without_a_clone(self):
        self.assertEqual(
            behind_through(Reader([]), "acme/x", "/nowhere", "develop", "main"), []
        )

    def test_listed_commits_are_answered_on_a_clone(self):
        origin = self.tmp_path / "origin"
        origin.mkdir()
        git(origin, "init", "-q", "-b", "main")
        (origin / "a.txt").write_text(LINES, encoding="utf-8")
        git(origin, "add", "-A")
        git(origin, "commit", "-qm", "chore: bootstrap")
        git(origin, "branch", "develop")
        (origin / "a.txt").write_text(LINES.replace("line5", "LINE5"), encoding="utf-8")
        git(origin, "commit", "-qam", "fix: five")
        row = CommitRow("x", "fix: five", None, None)

        found = behind_through(Reader([row]), "acme/x", str(origin), "develop", "main")

        self.assertEqual([m.subject for m in found], ["fix: five"])

    def test_stable_is_main_before_master(self):
        self.assertEqual(stable_of(["develop", "master", "main"]), "main")
        self.assertEqual(stable_of(["develop", "master"]), "master")
        self.assertIsNone(stable_of(["develop"]))


class ConflictsTest(BehindCase):
    def test_the_files_both_sides_changed_conflict(self):
        self.edit("line5", "MAIN5", "fix: five on main")
        self.on("develop")
        self.edit("line5", "DEV5", "feat: five on develop")

        self.assertEqual(conflicts(self.repo, "develop", "main"), ["a.txt"])

    def test_a_clean_merge_has_no_conflict(self):
        self.edit("line5", "MAIN5", "fix: five on main")
        self.on("develop")
        self.edit("b", "bb", "feat: b", "b.txt")

        self.assertEqual(conflicts(self.repo, "develop", "main"), [])


class SurveyTest(TempCase):
    def test_a_conflicting_hotfix_is_missing_and_conflicts(self):
        origin = self.tmp_path / "origin"
        origin.mkdir()
        git(origin, "init", "-q", "-b", "main")
        (origin / "a.txt").write_text(LINES, encoding="utf-8")
        git(origin, "add", "-A")
        git(origin, "commit", "-qm", "chore: bootstrap")
        git(origin, "checkout", "-qb", "develop")
        (origin / "a.txt").write_text(LINES.replace("line5", "DEV5"), encoding="utf-8")
        git(origin, "commit", "-qam", "feat: five")
        git(origin, "checkout", "-q", "main")
        (origin / "a.txt").write_text(LINES.replace("line5", "MAIN5"), encoding="utf-8")
        git(origin, "commit", "-qam", "fix: five")
        row = CommitRow("x", "fix: five", None, None)

        found = survey_through(Reader([row]), "acme/x", str(origin), "develop", "main")

        self.assertEqual(
            ([m.subject for m in found.missing], found.conflicts),
            (["fix: five"], ["a.txt"]),
        )
