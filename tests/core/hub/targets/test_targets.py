import unittest
from pathlib import Path
from unittest import mock

from action_platform.core.exception import ActionPlatformError
from action_platform.core.hub import targets
from action_platform.core.hub.lint.models import Rule, Severity
from action_platform.core.hub.targets import Adapter, Scope, registry

SKILL = b"""---
name: demo-skill
description: Demo of a skill. Use when testing the targets core.
targets: [claude]
---

# Demo

Body of the demo skill with enough text to be a real document for the lint.
"""


def has_marker(context):
    return (
        None if b"marker" in context.package.get("extra.txt", b"") else "marker missing"
    )


class Dummy(Adapter):
    name = "dummy"
    rules = (
        Rule(
            "dummy-marker", Severity.SOFT, 20, "needs the marker", "add it", has_marker
        ),
    )

    def render(self, package):
        return {f"rules/{path}": content for path, content in package.items()}

    def install_path(self, scope, slug, root=None):
        return Path("/dummy") / Scope(scope).value / slug


class RegistryTest(unittest.TestCase):
    def setUp(self):
        patcher = mock.patch.dict(registry.ADAPTERS, clear=False)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_claude_is_registered(self):
        self.assertIn("claude", targets.names())

    def test_codex_is_registered(self):
        self.assertIn("codex", targets.names())

    def test_cursor_is_registered(self):
        self.assertIn("cursor", targets.names())

    def test_gemini_is_registered(self):
        self.assertIn("gemini", targets.names())

    def test_chatgpt_is_registered(self):
        self.assertIn("chatgpt", targets.names())

    def test_qwen_is_registered(self):
        self.assertIn("qwen", targets.names())

    def test_copilot_is_registered(self):
        self.assertIn("copilot", targets.names())

    def test_windsurf_is_registered(self):
        self.assertIn("windsurf", targets.names())

    def test_unknown_target_is_rejected(self):
        with self.assertRaises(ActionPlatformError):
            targets.get("nope")

    def test_new_adapter_needs_no_core_change(self):
        targets.register(Dummy())

        self.assertIn("dummy", targets.names())
        self.assertEqual(
            targets.get("dummy").install_path("user", "demo"), Path("/dummy/user/demo")
        )
        self.assertIn("rules/SKILL.md", targets.render("dummy", {"SKILL.md": SKILL}))

    def test_duplicate_registration_is_rejected(self):
        targets.register(Dummy())

        with self.assertRaises(ActionPlatformError):
            targets.register(Dummy())

    def test_lint_rejects_unknown_declared_target(self):
        with self.assertRaises(ActionPlatformError):
            targets.lint_targets({"SKILL.md": SKILL}, ["nope"])


class VariantTest(unittest.TestCase):
    def test_variant_overrides_canonical_file(self):
        package = {
            "SKILL.md": SKILL,
            "notes.md": b"canonical",
            "variants/claude/notes.md": b"claude",
            "variants/other/notes.md": b"other",
        }

        resolved = targets.resolve(package, "claude")

        self.assertEqual(resolved["notes.md"], b"claude")
        self.assertEqual(resolved["SKILL.md"], SKILL)
        self.assertFalse([p for p in resolved if p.startswith("variants/")])

    def test_variant_adds_a_file(self):
        package = {"SKILL.md": SKILL, "variants/claude/extra.md": b"x"}

        self.assertIn("extra.md", targets.resolve(package, "claude"))

    def test_other_targets_variant_is_ignored(self):
        package = {"SKILL.md": SKILL, "variants/other/SKILL.md": b"broken"}

        self.assertEqual(targets.resolve(package, "claude")["SKILL.md"], SKILL)

    def test_variant_fixes_a_broken_canonical_skill(self):
        broken = {"SKILL.md": b"no frontmatter", "variants/claude/SKILL.md": SKILL}

        report = targets.lint_targets(broken, ["claude"])

        self.assertEqual(report.targets["claude"].hard_failures, [])

    def test_render_applies_the_variant(self):
        package = {"SKILL.md": b"canonical", "variants/claude/SKILL.md": SKILL}

        self.assertEqual(targets.render("claude", package), {"SKILL.md": SKILL})

    def test_declared_variants(self):
        package = {"SKILL.md": SKILL, "variants/a/x.md": b"", "variants/b/y.md": b""}

        self.assertEqual(targets.variants.declared(package), ["a", "b"])


class ScoreTest(unittest.TestCase):
    def setUp(self):
        patcher = mock.patch.dict(registry.ADAPTERS, clear=False)
        patcher.start()
        self.addCleanup(patcher.stop)
        targets.register(Dummy())

    def test_declared_targets_come_from_the_frontmatter(self):
        self.assertEqual(targets.declared({"SKILL.md": SKILL}), ["claude"])

    def test_overall_is_the_minimum_over_targets(self):
        package = {"SKILL.md": SKILL}

        report = targets.lint_targets(package, ["claude", "dummy"])
        scores = {name: r.score for name, r in report.targets.items()}

        self.assertLess(scores["dummy"], scores["claude"])
        self.assertEqual(report.score, min(scores.values()))
        self.assertEqual(report.score, scores["dummy"])

    def test_variant_changes_only_its_target_score(self):
        plain = targets.lint_targets(
            {"SKILL.md": SKILL, "extra.txt": b"plain"}, ["claude", "dummy"]
        )
        varied = targets.lint_targets(
            {
                "SKILL.md": SKILL,
                "extra.txt": b"plain",
                "variants/dummy/extra.txt": b"marker",
            },
            ["claude", "dummy"],
        )

        self.assertEqual(
            varied.targets["dummy"].score, plain.targets["dummy"].score + 20
        )
        self.assertEqual(varied.targets["claude"].score, plain.targets["claude"].score)

    def test_hard_failure_in_one_target_zeroes_the_overall(self):
        package = {"SKILL.md": SKILL, "variants/claude/SKILL.md": b"broken"}

        report = targets.lint_targets(package, ["claude", "dummy"])

        self.assertEqual(report.targets["claude"].score, 0)
        self.assertEqual(report.score, 0)
        self.assertFalse(report.accepted)

    def test_no_declared_target_falls_back_to_the_canonical_lint(self):
        package = {"SKILL.md": SKILL.replace(b"targets: [claude]\n", b"")}

        report = targets.lint_targets(package)

        self.assertEqual(list(report.targets), ["canonical"])
        self.assertEqual(report.score, report.targets["canonical"].score)

    def test_report_serializes(self):
        data = targets.lint_targets({"SKILL.md": SKILL}, ["claude"]).to_dict()

        self.assertEqual(list(data["targets"]), ["claude"])
        self.assertEqual(data["score"], data["targets"]["claude"]["score"])


if __name__ == "__main__":
    unittest.main()
