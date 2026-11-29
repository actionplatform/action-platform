"""action_platform.core.release.notes — inputs under ref ids, bullets kept only when they cite them, breaking changes from the commits."""

from __future__ import annotations

import unittest

from action_platform.core.ai.runner import AIRunner
from action_platform.core.context import ChangeText, CommitRow
from action_platform.core.release.notes import (
    BreakingNote,
    Note,
    ReleaseNotes,
    ReleaseNotesTask,
    breaking_of,
    gather,
    markdown,
    previous_tag,
)
from action_platform.providers.ai.fake import FakeProvider


def row(sha: str, message: str) -> CommitRow:
    return CommitRow(
        sha=sha,
        subject=message.split("\n", 1)[0],
        author=None,
        date=None,
        message=message,
    )


class Reader:
    def __init__(self, rows, prs=None, issues=None):
        self.rows = rows
        self.prs = prs or {}
        self.issues = issues or {}
        self.compared: list[tuple] = []

    def compare(self, repo, base, head):
        self.compared.append((base, head))

        return self.rows

    def commits(self, repo, ref, limit=50, path=None):
        return self.rows

    def file(self, repo, ref, path):
        return None

    def listing(self, repo, ref, path):
        return []

    def tags(self, repo):
        return []

    def change_request(self, repo, number):
        return self.prs.get(number)

    def issue(self, repo, number):
        return self.issues.get(number)

    def release_of(self, repo, tag):
        return None

    def update_release(self, repo, tag, body):
        return None


ROWS = [
    row(
        "aaaaaaa1",
        "feat(api)!: drop the v0 routes (#12)\n\nBREAKING CHANGE: call /api/v1 instead",
    ),
    row("bbbbbbb2", "fix: login loops on an expired session (#13)"),
    row("ccccccc3", "chore(deps): bump axios to 1.8"),
]


class CollectTest(unittest.TestCase):
    def test_commits_pull_requests_and_closed_issues_get_ref_ids(self):
        reader = Reader(
            ROWS,
            prs={
                12: ChangeText(12, "Drop v0", "Closes #4", "https://h/pull/12"),
            },
            issues={
                4: ChangeText(4, "v0 is confusing", "", None),
                13: ChangeText(13, "Login loop", "", None),
            },
        )
        found = gather(
            reader,
            "a/b",
            "v2.0.0",
            "## v2.0.0 — 2026-11-29\n\n### Fixes\n- x",
            "v1.0.0",
            "main",
        )

        self.assertEqual(reader.compared, [("v1.0.0", "main")])
        self.assertEqual(
            set(found.refs),
            {
                "commit:aaaaaaa",
                "commit:bbbbbbb",
                "commit:ccccccc",
                "pr:12",
                "issue:4",
                "issue:13",
            },
        )
        inputs = {i.ref: i for i in ReleaseNotesTask().collect(found)}
        self.assertEqual(inputs["pr:12"].content, "Drop v0\n\nCloses #4")
        self.assertIn("commit:aaaaaaa: drop the v0 routes", inputs["breaking"].content)
        self.assertEqual(inputs["changelog"].content, "### Fixes\n- x")

    def test_a_host_that_describes_nothing_leaves_the_commits(self):
        class Plain:
            def compare(self, repo, base, head):
                return ROWS

        found = gather(Plain(), "a/b", "v2.0.0", "", "v1.0.0", "main")

        self.assertEqual(len(found.refs), 3)


class BreakingTest(unittest.TestCase):
    def test_a_bang_and_a_footer_both_declare_a_breaking_change(self):
        bang = breaking_of(row("1234567x", "feat!: new config format"))
        footer = breaking_of(
            row(
                "7654321x",
                "refactor: settings\n\nBREAKING CHANGE: rename `port`\nto `listen`",
            )
        )

        self.assertEqual(
            (bang.ref, bang.text, bang.migration),
            ("commit:1234567", "new config format", ""),
        )
        self.assertEqual(footer.migration, "rename `port` to `listen`")
        self.assertIsNone(breaking_of(row("1", "feat: nothing breaks")))


class GroundedTest(unittest.TestCase):
    def found(self):
        return gather(Reader(ROWS), "a/b", "v2.0.0", "", "v1.0.0", "main")

    def test_a_bullet_citing_no_input_is_dropped(self):
        notes = ReleaseNotes(
            headline="A faster, safer login.",
            fixes=[
                Note(text="Login no longer loops.", refs=["commit:bbbbbbb"]),
                Note(text="Dark mode everywhere.", refs=["pr:999"]),
                Note(text="Uncited.", refs=[]),
            ],
            dependencies=[
                Note(text="axios 1.8", refs=["commit:ccccccc", "commit:zzz"])
            ],
        )
        checked = ReleaseNotesTask().validate(notes, self.found())
        kept = checked.value

        self.assertEqual([n.text for n in kept.fixes], ["Login no longer loops."])
        self.assertEqual(kept.dependencies[0].refs, ["commit:ccccccc"])
        self.assertIn("fixes[1]", [d.field for d in checked.dropped])
        self.assertIn("fixes[2]", [d.field for d in checked.dropped])

    def test_a_declared_breaking_change_the_model_left_out_comes_back(self):
        checked = ReleaseNotesTask().validate(
            ReleaseNotes(
                headline="x", fixes=[Note(text="Fixed", refs=["commit:bbbbbbb"])]
            ),
            self.found(),
        )
        kept = checked.value

        self.assertEqual(
            [(b.text, b.refs, b.migration) for b in kept.breaking],
            [("drop the v0 routes", ["commit:aaaaaaa"], "call /api/v1 instead")],
        )
        self.assertEqual([d.field for d in checked.dropped], ["breaking"])

    def test_the_changelog_is_no_citation(self):
        kept = (
            ReleaseNotesTask()
            .validate(
                ReleaseNotes(
                    headline="x", fixes=[Note(text="y", refs=["changelog", "pr:1"])]
                ),
                gather(Reader(ROWS[1:]), "a/b", "v2", "", "v1", "main"),
            )
            .value
        )

        self.assertTrue(kept.empty)


class RunTest(unittest.TestCase):
    def test_an_invented_bullet_is_refused_and_asked_again(self):
        found = gather(Reader(ROWS), "a/b", "v2.0.0", "## v2.0.0", "v1.0.0", "main")
        invented = {
            "headline": "Version 2.",
            "breaking": [
                {
                    "text": "v0 is gone.",
                    "refs": ["commit:aaaaaaa"],
                    "migration": "Call /api/v1.",
                }
            ],
            "fixes": [
                {"text": "Login works.", "refs": ["commit:bbbbbbb"]},
                {"text": "Faster by 40%.", "refs": ["commit:fffffff"]},
            ],
        }
        honest = {**invented, "fixes": invented["fixes"][:1]}
        provider = FakeProvider(answers=[invented, honest])
        outcome = AIRunner().run(ReleaseNotesTask(), found, provider)

        self.assertEqual(outcome.attempts, 2)
        self.assertIn("fixes[1]", provider.requests[1].feedback)
        self.assertEqual([n.text for n in outcome.value.fixes], ["Login works."])
        self.assertEqual(outcome.dropped, [])
        self.assertIn("release notes", provider.requests[0].system)


class PreviousTagTest(unittest.TestCase):
    def test_the_tag_before_under_the_same_prefix(self):
        tags = [
            "v1.0.0",
            "v1.1.0-rc.1",
            "v1.1.0",
            "v2.0.0-rc.1",
            "api/v9.0.0",
            "v2.0.0",
        ]

        self.assertEqual(previous_tag(tags, "v2.0.0"), "v1.1.0")
        self.assertEqual(previous_tag(tags, "v2.0.0-rc.1"), "v1.1.0")
        self.assertEqual(previous_tag(tags, "v1.1.0"), "v1.0.0")
        self.assertIsNone(previous_tag(tags, "v1.0.0"))
        self.assertIsNone(previous_tag(tags, "api/v9.0.0"))


class MarkdownTest(unittest.TestCase):
    def test_sections_cite_their_refs_and_breaking_changes_carry_the_migration(self):
        found = gather(
            Reader(ROWS, prs={12: ChangeText(12, "Drop v0", "", "https://h/pull/12")}),
            "a/b",
            "v2.0.0",
            "",
            "v1.0.0",
            "main",
        )
        text = markdown(
            ReleaseNotes(
                headline="Version 2.",
                breaking=[
                    BreakingNote(
                        text="v0 routes are gone.",
                        refs=["pr:12"],
                        migration="Call /api/v1.",
                    )
                ],
                fixes=[Note(text="Login works.", refs=["commit:bbbbbbb"])],
            ),
            found,
        )

        self.assertTrue(text.startswith("Version 2.\n"))
        self.assertIn(
            "### Breaking changes\n\n- v0 routes are gone. ([#12](https://h/pull/12))\n  - Migration: Call /api/v1.",
            text,
        )
        self.assertIn("- Login works. (bbbbbbb)", text)
        self.assertNotIn("### Security", text)
