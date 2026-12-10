import unittest
from pathlib import Path

from action_platform.core.hub.lint.models import Severity
from action_platform.core.hub.targets import get

FIXTURES = Path(__file__).parent / "fixtures" / "claude"


def load(kind, case):
    root = FIXTURES / kind / case

    return {
        path.relative_to(root).as_posix(): path.read_bytes().replace(b"\r\n", b"\n")
        for path in sorted(root.rglob("*"))
        if path.is_file()
    }


def mutate(case, old, new):
    package = load("valid", case)
    package["SKILL.md"] = package["SKILL.md"].decode().replace(old, new).encode()

    return package


def rules(package):
    return {finding.rule for finding in get("claude").validate(package)}


def hard_rules(package):
    return {
        finding.rule
        for finding in get("claude").validate(package)
        if finding.severity is Severity.HARD
    }


class ClaudeValidTest(unittest.TestCase):
    def test_minimal_skill_has_no_findings(self):
        self.assertEqual(get("claude").validate(load("valid", "minimal")), [])

    def test_full_skill_has_no_hard_findings(self):
        self.assertEqual(hard_rules(load("valid", "full")), set())


class ClaudeInvalidTest(unittest.TestCase):
    def test_missing_skill_md(self):
        self.assertEqual(
            hard_rules(load("invalid", "no-skill-md")), {"claude-skill-md"}
        )

    def test_missing_frontmatter(self):
        self.assertIn(
            "claude-frontmatter", hard_rules(load("invalid", "no-frontmatter"))
        )

    def test_name_with_uppercase_and_underscore(self):
        self.assertIn(
            "claude-name-shape", hard_rules(load("invalid", "name-uppercase"))
        )

    def test_name_with_reserved_word(self):
        self.assertEqual(
            hard_rules(load("invalid", "name-reserved")), {"claude-name-reserved"}
        )

    def test_empty_description(self):
        self.assertIn(
            "claude-description-present",
            hard_rules(load("invalid", "description-empty")),
        )

    def test_description_with_xml_tags(self):
        self.assertEqual(
            hard_rules(load("invalid", "description-xml")), {"claude-no-xml"}
        )

    def test_name_at_the_limit_passes_and_over_it_fails(self):
        ok = mutate("minimal", "pdf-processing", "a" * 64)
        over = mutate("minimal", "pdf-processing", "a" * 65)

        self.assertNotIn("claude-name-shape", rules(ok))
        self.assertIn("claude-name-shape", rules(over))

    def test_description_at_the_limit_passes_and_over_it_fails(self):
        base = "Extract text and tables from PDF files. Use when the user mentions PDFs, forms or document extraction."
        ok = mutate("minimal", base, "x" * 1024)
        over = mutate("minimal", base, "x" * 1025)

        self.assertNotIn("claude-description-length", rules(ok))
        self.assertIn("claude-description-length", rules(over))

    def test_compatibility_over_500_characters(self):
        ok = mutate("full", "Needs git and a POSIX shell.", "x" * 500)
        over = mutate("full", "Needs git and a POSIX shell.", "x" * 501)

        self.assertNotIn("claude-compatibility-length", rules(ok))
        self.assertIn("claude-compatibility-length", rules(over))

    def test_long_body_is_a_soft_finding(self):
        package = load("valid", "minimal")
        package["SKILL.md"] += b"line\n" * 500

        findings = {f.rule: f for f in get("claude").validate(package)}

        self.assertEqual(findings["claude-body-length"].severity, Severity.SOFT)

    def test_unknown_key_is_a_soft_finding(self):
        package = mutate("minimal", "---\n\n#", "---\n\n#")
        package["SKILL.md"] = package["SKILL.md"].replace(
            b"\n---\n", b"\nflavor: mint\n---\n", 1
        )

        findings = {f.rule: f for f in get("claude").validate(package)}

        self.assertEqual(findings["claude-unknown-keys"].severity, Severity.SOFT)

    def test_hub_keys_flagged_for_upload_not_as_unknown(self):
        found = rules(load("valid", "full"))

        self.assertIn("claude-upload-keys", found)
        self.assertNotIn("claude-unknown-keys", found)


class ClaudeLayoutTest(unittest.TestCase):
    def test_user_install_path(self):
        path = get("claude").install_path("user", "pdf-processing")

        self.assertEqual(path, Path.home() / ".claude" / "skills" / "pdf-processing")

    def test_project_install_path(self):
        path = get("claude").install_path("project", "pdf-processing", Path("/repo"))

        self.assertEqual(path, Path("/repo/.claude/skills/pdf-processing"))

    def test_render_keeps_the_canonical_folder(self):
        package = load("valid", "full")

        self.assertEqual(get("claude").render(package), package)


if __name__ == "__main__":
    unittest.main()
