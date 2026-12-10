import json
import unittest

from action_platform.core.exception import ActionPlatformError
from action_platform.core.hub.lint import (
    REGISTRY,
    RULESET_VERSION,
    Band,
    Severity,
    lint,
)
from action_platform.core.hub.lint.frontmatter import FrontmatterError, parse, split

SKILL = """---
name: deploy-checks
description: Run the pre-deploy checks of a service. Use when a release is about to go out and the team wants a go or no-go.
version: 1.2.0
license: MIT
---

# Deploy checks

## When to use

Use it before every release of a service so that nothing ships with a red pipeline or a pending migration.

## Steps

1. Read the checklist in [the checklist](references/checklist.md).
2. Run the script `scripts/check.sh` against the target environment.
3. Report the result with the evidence the script printed.

### Evidence

Keep the output of each step for the release notes.
"""


def skill(text=SKILL, without=(), **files):
    package = {
        "SKILL.md": text.encode(),
        "CHANGELOG.md": b"# Changelog\n\n## 1.2.0\n\n- Adds the migration check.\n",
        "references/checklist.md": b"# Checklist\n\n- pipeline is green\n",
        "scripts/check.sh": b"#!/bin/sh\necho ok\n",
    }

    for path in without:
        package.pop(path)

    package.update({path.replace("__", "/"): data for path, data in files.items()})

    return package


def plugin(**manifest):
    data = {
        "name": "dokploy",
        "version": "1.0.0",
        "description": "Deploy to Dokploy from the platform",
        "pypi": "apx-dokploy",
        "min_core": "0.53",
        "needs": ["net: *.dokploy.com", "env: DOKPLOY_URL", "tool: docker"],
    }
    data.update(manifest)

    return {
        "plugin.json": json.dumps(data).encode(),
        "README.md": b"# apx-dokploy\n\nDeploys apps to Dokploy.\n",
    }


def asset(**manifest):
    data = {
        "name": "release-prompt",
        "type": "prompt",
        "mime": "text/markdown",
        "description": "The prompt that drafts release notes",
        "main": "prompt.md",
    }
    data.update(manifest)

    return {
        "asset.json": json.dumps(data).encode(),
        "prompt.md": b"Write the release notes.\n",
    }


def failed(report):
    return {finding.rule for finding in report.findings}


class SkillLintTest(unittest.TestCase):
    def test_perfect_skill_scores_100(self):
        report = lint("skill", skill(), slug="deploy-checks")

        self.assertEqual(report.findings, [])
        self.assertEqual(report.score, 100)
        self.assertEqual(report.band, Band.EXCELLENT)
        self.assertTrue(report.accepted)
        self.assertEqual(report.ruleset_version, RULESET_VERSION)

    def test_weights_of_each_kind_sum_to_100(self):
        for kind, rules in REGISTRY.items():
            soft = sum(rule.weight for rule in rules if rule.severity is Severity.SOFT)

            self.assertEqual(soft, 100, kind)

    def test_missing_skill_md_is_rejected(self):
        report = lint("skill", skill(without=("SKILL.md",)))

        self.assertFalse(report.accepted)
        self.assertEqual(report.score, 0)
        self.assertEqual(report.band, Band.BLOCKED)
        self.assertIn("skill-md-missing", {f.rule for f in report.hard_failures})

    def test_invalid_frontmatter_is_rejected(self):
        report = lint("skill", skill(**{"SKILL.md": b"no frontmatter here"}))

        self.assertFalse(report.accepted)
        self.assertIn("skill-md-missing", {f.rule for f in report.hard_failures})

    def test_secret_is_rejected(self):
        token = "ghp_" + "a1B2c3D4e5F6g7H8i9J0k1L2m3N4o5P6q7R8"
        package = skill()
        package["references/checklist.md"] = f"token {token}\n".encode()

        report = lint("skill", package, slug="deploy-checks")

        self.assertFalse(report.accepted)
        self.assertIn("secret-detected", {f.rule for f in report.hard_failures})

    def test_assigned_secret_is_rejected(self):
        package = skill()
        package["scripts/check.sh"] = b'API_KEY="q8w7e6r5t4y3u2i1o0p9a8s7"\n'

        report = lint("skill", package, slug="deploy-checks")

        self.assertIn("secret-detected", {f.rule for f in report.hard_failures})

    def test_path_traversal_is_rejected(self):
        for path in ("../evil.md", "a/../../evil.md", "/etc/passwd", "a\\b.md"):
            package = skill()
            package[path] = b"x"

            report = lint("skill", package, slug="deploy-checks")

            self.assertFalse(report.accepted, path)
            self.assertIn("path-traversal", {f.rule for f in report.hard_failures})

    def test_bad_name_is_rejected(self):
        for name in ("Deploy_Checks", "deploy checks", "other-name"):
            text = SKILL.replace("name: deploy-checks", f"name: {name}")

            report = lint("skill", skill(text), slug="deploy-checks")

            self.assertFalse(report.accepted, name)
            self.assertIn("name-invalid", {f.rule for f in report.hard_failures})

    def test_unknown_key_is_outside_the_schema(self):
        text = SKILL.replace("license: MIT", "license: MIT\nowner: me")

        report = lint("skill", skill(text), slug="deploy-checks")

        self.assertIn("manifest-schema", {f.rule for f in report.hard_failures})

    def test_version_must_be_semver(self):
        text = SKILL.replace("version: 1.2.0", "version: one")

        report = lint("skill", skill(text), slug="deploy-checks")

        self.assertIn("version-not-semver", {f.rule for f in report.hard_failures})

    def test_short_description_loses_points(self):
        text = SKILL.replace(
            "description: Run the pre-deploy checks of a service. Use when a release is about to go out and the team wants a go or no-go.",
            "description: Use when deploying",
        )

        report = lint("skill", skill(text), slug="deploy-checks")

        self.assertEqual(failed(report), {"description-length"})
        self.assertEqual(report.score, 90)
        self.assertTrue(report.accepted)

    def test_description_without_trigger_loses_points(self):
        text = SKILL.replace("Use when a release", "For a release")

        report = lint("skill", skill(text), slug="deploy-checks")

        self.assertEqual(failed(report), {"description-trigger"})
        self.assertEqual(report.score, 90)

    def test_todo_loses_points(self):
        text = SKILL.replace("Keep the output", "TODO keep the output")

        report = lint("skill", skill(text), slug="deploy-checks")

        self.assertEqual(failed(report), {"no-placeholder"})
        self.assertEqual(report.score, 90)
        self.assertEqual(report.band, Band.EXCELLENT)

    def test_below_minimum_is_rejected_with_report(self):
        text = SKILL.replace("Keep the output", "TODO keep the output").replace(
            "Use when a release", "For a release"
        )
        package = skill(text, without=("CHANGELOG.md",), notes__orphan_md=b"nobody")

        report = lint("skill", package, minimum=95, slug="deploy-checks")

        self.assertFalse(report.accepted)
        self.assertEqual(report.band, Band.BLOCKED)
        self.assertEqual(report.hard_failures, [])
        self.assertLess(report.score, 95)
        self.assertTrue({"no-placeholder", "changelog", "no-orphans"} <= failed(report))
        self.assertTrue(all(f.fix and f.message for f in report.findings))

    def test_good_band(self):
        text = SKILL.replace("Keep the output", "TODO keep the output")
        package = skill(text, without=("CHANGELOG.md",))

        report = lint("skill", package, slug="deploy-checks")

        self.assertEqual(report.score, 84)
        self.assertEqual(report.band, Band.GOOD)

    def test_missing_reference_and_orphan(self):
        package = skill(without=("references/checklist.md",), extra__lonely_md=b"x")

        report = lint("skill", package, slug="deploy-checks")

        self.assertEqual(failed(report), {"references-exist", "no-orphans"})

    def test_binary_and_limits(self):
        package = skill()
        package["tools/run.bin"] = b"\x00\x01\x02" * 10
        package["references/checklist.md"] = b"# Checklist\n" + b"x" * (300 * 1024)

        report = lint("skill", package, slug="deploy-checks")

        self.assertTrue({"no-binaries", "file-size"} <= failed(report))

    def test_version_must_grow(self):
        report = lint("skill", skill(), slug="deploy-checks", previous="1.2.0")

        self.assertEqual(failed(report), {"version-bump"})

        report = lint("skill", skill(), slug="deploy-checks", previous="1.1.9")

        self.assertEqual(report.score, 100)

    def test_headings_must_not_skip(self):
        text = SKILL.replace("### Evidence", "#### Evidence")

        report = lint("skill", skill(text), slug="deploy-checks")

        self.assertEqual(failed(report), {"headings-order"})

    def test_missing_sections(self):
        text = SKILL.replace("## When to use", "## Context").replace(
            "## Steps", "## Plan"
        )

        report = lint("skill", skill(text), slug="deploy-checks")

        self.assertEqual(failed(report), {"sections"})

    def test_unknown_kind(self):
        with self.assertRaises(ActionPlatformError):
            lint("recipe", {})

    def test_report_serializes(self):
        data = lint("skill", skill(), slug="deploy-checks").to_dict()

        self.assertEqual(data["band"], "excellent")
        self.assertTrue(data["accepted"])
        json.dumps(data)


class PluginLintTest(unittest.TestCase):
    def test_perfect_plugin_scores_100(self):
        report = lint("plugin", plugin())

        self.assertEqual(report.score, 100)
        self.assertTrue(report.accepted)

    def test_hard_failures(self):
        self.assertIn(
            "manifest-missing",
            {f.rule for f in lint("plugin", {"README.md": b"x"}).hard_failures},
        )
        self.assertIn(
            "manifest-schema",
            {f.rule for f in lint("plugin", plugin(extra="x")).hard_failures},
        )
        self.assertIn(
            "version-not-semver",
            {f.rule for f in lint("plugin", plugin(version="latest")).hard_failures},
        )

    def test_needs_pypi_core_and_readme(self):
        report = lint(
            "plugin", plugin(needs=["internet"], pypi="dokploy", min_core="x")
        )

        self.assertEqual(failed(report), {"needs-valid", "pypi-prefix", "min-core"})

        package = plugin()
        package.pop("README.md")
        package["plugin.json"] = json.dumps({"name": "x", "version": "1.0.0"}).encode()

        report = lint("plugin", package)

        self.assertTrue(
            {"needs-declared", "readme", "min-core", "pypi-prefix"} <= failed(report)
        )
        self.assertFalse(report.accepted)


class AssetLintTest(unittest.TestCase):
    def test_perfect_asset_scores_100(self):
        report = lint("asset", asset())

        self.assertEqual(report.score, 100)
        self.assertTrue(report.accepted)

    def test_manifest_fields(self):
        report = lint("asset", asset(type="", mime="markdown", main="gone.md"))

        self.assertEqual(failed(report), {"type", "mime", "main-present"})
        self.assertFalse(report.accepted)

    def test_hard_failures(self):
        self.assertIn(
            "manifest-missing",
            {f.rule for f in lint("asset", {"prompt.md": b"x"}).hard_failures},
        )
        self.assertIn(
            "version-not-semver",
            {f.rule for f in lint("asset", asset(version="x")).hard_failures},
        )

    def test_size_limit(self):
        package = asset()
        package["prompt.md"] = b"x" * (5 * 1024 * 1024 + 1)

        self.assertIn("size", failed(lint("asset", package)))

    def test_description(self):
        self.assertIn("description", failed(lint("asset", asset(description="short"))))


class FrontmatterTest(unittest.TestCase):
    def test_parses_scalars_lists_and_mappings(self):
        block = (
            "name: demo\n"
            'description: "quoted: value"\n'
            "targets: [claude, codex]\n"
            "allowed-tools:\n  - Read\n  - Bash\n"
            "metadata:\n  owner: team\n"
            "long: >\n  one\n  two\n"
        )

        data = parse(block)

        self.assertEqual(data["description"], "quoted: value")
        self.assertEqual(data["targets"], ["claude", "codex"])
        self.assertEqual(data["allowed-tools"], ["Read", "Bash"])
        self.assertEqual(data["metadata"], {"owner": "team"})
        self.assertEqual(data["long"], "one two")

    def test_rejects_malformed_input(self):
        for text in ("no fence", "---\nname: x\n"):
            with self.assertRaises(FrontmatterError):
                split(text)

        for block in ("just text", "a: 1\na: 2", "  indented: 1", 'a: "open'):
            with self.assertRaises(FrontmatterError):
                parse(block)


if __name__ == "__main__":
    unittest.main()
