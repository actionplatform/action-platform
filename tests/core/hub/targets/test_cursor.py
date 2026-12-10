import unittest
from pathlib import Path

from action_platform.core.hub.lint.models import Severity
from action_platform.core.hub.targets import get

FIXTURES = Path(__file__).parent / "fixtures" / "cursor"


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


def findings(package, slug=None):
    return {f.rule: f for f in get("cursor").validate(package, slug)}


def rules(package, slug=None):
    return set(findings(package, slug))


def hard_rules(package):
    return {
        finding.rule
        for finding in get("cursor").validate(package)
        if finding.severity is Severity.HARD
    }


class CursorValidTest(unittest.TestCase):
    def test_minimal_skill_has_no_findings(self):
        self.assertEqual(get("cursor").validate(load("valid", "minimal")), [])

    def test_full_skill_has_no_findings(self):
        self.assertEqual(get("cursor").validate(load("valid", "full")), [])


class CursorInvalidTest(unittest.TestCase):
    def test_missing_skill_md(self):
        self.assertEqual(
            hard_rules(load("invalid", "no-skill-md")), {"cursor-skill-md"}
        )

    def test_missing_frontmatter(self):
        self.assertIn(
            "cursor-frontmatter", hard_rules(load("invalid", "no-frontmatter"))
        )

    def test_name_with_uppercase_and_underscore(self):
        self.assertIn(
            "cursor-name-shape", hard_rules(load("invalid", "name-uppercase"))
        )

    def test_empty_description(self):
        self.assertIn(
            "cursor-description-present",
            hard_rules(load("invalid", "description-empty")),
        )

    def test_name_at_the_limit_passes_and_over_it_fails(self):
        ok = mutate("minimal", "pdf-processing", "a" * 64)
        over = mutate("minimal", "pdf-processing", "a" * 65)

        self.assertNotIn("cursor-name-shape", rules(ok))
        self.assertIn("cursor-name-shape", rules(over))

    def test_description_at_the_limit_passes_and_over_it_fails(self):
        base = "Extract text and tables from PDF files. Use when the user mentions PDFs, forms or document extraction."
        ok = mutate("minimal", base, "x" * 1024)
        over = mutate("minimal", base, "x" * 1025)

        self.assertNotIn("cursor-description-length", rules(ok))
        self.assertIn("cursor-description-length", rules(over))

    def test_compatibility_over_500_characters(self):
        ok = mutate("full", "Needs git and a POSIX shell.", "x" * 500)
        over = mutate("full", "Needs git and a POSIX shell.", "x" * 501)

        self.assertNotIn("cursor-compatibility-length", rules(ok))
        self.assertIn("cursor-compatibility-length", rules(over))

    def test_name_differing_from_the_folder_is_a_hard_finding(self):
        package = load("valid", "minimal")

        self.assertNotIn("cursor-name-slug", rules(package, "pdf-processing"))
        self.assertNotIn("cursor-name-slug", rules(package))
        self.assertEqual(
            findings(package, "other")["cursor-name-slug"].severity, Severity.HARD
        )

    def test_cursor_keys_are_known(self):
        package = load("valid", "minimal")
        package["SKILL.md"] = package["SKILL.md"].replace(
            b"\n---\n", b"\npaths: '**/*.pdf'\ndisable-model-invocation: true\n---\n", 1
        )

        self.assertEqual(rules(package), set())

    def test_long_body_is_a_soft_finding(self):
        package = load("valid", "minimal")
        package["SKILL.md"] += b"line\n" * 500

        self.assertEqual(
            findings(package)["cursor-body-length"].severity, Severity.SOFT
        )

    def test_unknown_key_is_a_soft_finding(self):
        package = load("valid", "minimal")
        package["SKILL.md"] = package["SKILL.md"].replace(
            b"\n---\n", b"\nflavor: mint\n---\n", 1
        )

        self.assertEqual(
            findings(package)["cursor-unknown-keys"].severity, Severity.SOFT
        )

    def test_hub_keys_are_not_unknown(self):
        self.assertNotIn("cursor-unknown-keys", rules(load("valid", "full")))


class CursorLayoutTest(unittest.TestCase):
    def test_user_install_path(self):
        path = get("cursor").install_path("user", "pdf-processing")

        self.assertEqual(path, Path.home() / ".cursor" / "skills" / "pdf-processing")

    def test_project_install_path(self):
        path = get("cursor").install_path("project", "pdf-processing", Path("/repo"))

        self.assertEqual(path, Path("/repo/.cursor/skills/pdf-processing"))

    def test_render_keeps_the_canonical_folder(self):
        package = load("valid", "full")

        self.assertEqual(get("cursor").render(package), package)


if __name__ == "__main__":
    unittest.main()
