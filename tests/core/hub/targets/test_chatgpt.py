import unittest
from pathlib import Path

from action_platform.core.exception import ActionPlatformError
from action_platform.core.hub.lint.models import Severity
from action_platform.core.hub.targets import get

FIXTURES = Path(__file__).parent / "fixtures" / "chatgpt"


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
    return {f.rule: f for f in get("chatgpt").validate(package, slug)}


def rules(package, slug=None):
    return set(findings(package, slug))


def hard_rules(package):
    return {
        finding.rule
        for finding in get("chatgpt").validate(package)
        if finding.severity is Severity.HARD
    }


class ChatGPTValidTest(unittest.TestCase):
    def test_minimal_skill_has_no_findings(self):
        self.assertEqual(get("chatgpt").validate(load("valid", "minimal")), [])

    def test_full_skill_has_no_findings(self):
        self.assertEqual(get("chatgpt").validate(load("valid", "full")), [])


class ChatGPTInvalidTest(unittest.TestCase):
    def test_missing_skill_md(self):
        self.assertEqual(
            hard_rules(load("invalid", "no-skill-md")), {"chatgpt-skill-md"}
        )

    def test_missing_frontmatter(self):
        self.assertIn(
            "chatgpt-frontmatter", hard_rules(load("invalid", "no-frontmatter"))
        )

    def test_name_with_uppercase_and_underscore(self):
        self.assertIn(
            "chatgpt-name-shape", hard_rules(load("invalid", "name-uppercase"))
        )

    def test_name_with_doubled_hyphen(self):
        self.assertEqual(
            hard_rules(load("invalid", "name-hyphens")), {"chatgpt-name-shape"}
        )

    def test_name_with_edge_hyphen(self):
        self.assertIn(
            "chatgpt-name-shape",
            rules(mutate("minimal", "pdf-processing", "-pdf-processing")),
        )
        self.assertIn(
            "chatgpt-name-shape",
            rules(mutate("minimal", "pdf-processing", "pdf-processing-")),
        )

    def test_empty_description(self):
        self.assertIn(
            "chatgpt-description-present",
            hard_rules(load("invalid", "description-empty")),
        )

    def test_name_at_the_limit_passes_and_over_it_fails(self):
        ok = mutate("minimal", "pdf-processing", "a" * 64)
        over = mutate("minimal", "pdf-processing", "a" * 65)

        self.assertNotIn("chatgpt-name-shape", rules(ok))
        self.assertIn("chatgpt-name-shape", rules(over))

    def test_description_at_the_limit_passes_and_over_it_fails(self):
        base = "Extract text and tables from PDF files. Use when the user mentions PDFs, forms or document extraction."
        ok = mutate("minimal", base, "x" * 1024)
        over = mutate("minimal", base, "x" * 1025)

        self.assertNotIn("chatgpt-description-length", rules(ok))
        self.assertIn("chatgpt-description-length", rules(over))

    def test_compatibility_over_500_characters(self):
        ok = mutate("full", "Needs git and a POSIX shell.", "x" * 500)
        over = mutate("full", "Needs git and a POSIX shell.", "x" * 501)

        self.assertNotIn("chatgpt-compatibility-length", rules(ok))
        self.assertIn("chatgpt-compatibility-length", rules(over))

    def test_name_differing_from_the_folder_is_a_soft_finding(self):
        package = load("valid", "minimal")

        self.assertNotIn("chatgpt-name-slug", rules(package, "pdf-processing"))
        self.assertNotIn("chatgpt-name-slug", rules(package))
        self.assertEqual(
            findings(package, "other")["chatgpt-name-slug"].severity, Severity.SOFT
        )

    def test_long_body_is_a_soft_finding(self):
        package = load("valid", "minimal")
        package["SKILL.md"] += b"line\n" * 500

        self.assertEqual(
            findings(package)["chatgpt-body-length"].severity, Severity.SOFT
        )

    def test_unknown_key_is_a_soft_finding(self):
        package = load("valid", "minimal")
        package["SKILL.md"] = package["SKILL.md"].replace(
            b"\n---\n", b"\nflavor: mint\n---\n", 1
        )

        self.assertEqual(
            findings(package)["chatgpt-unknown-keys"].severity, Severity.SOFT
        )

    def test_hub_keys_are_not_unknown(self):
        self.assertNotIn("chatgpt-unknown-keys", rules(load("valid", "full")))


class ChatGPTExportTest(unittest.TestCase):
    def test_instructions_at_the_limits(self):
        base = "Read the file with pdfplumber and return its text."
        free = mutate("minimal", base, "x" * 1000)
        paid = mutate("minimal", base, "x" * 4000)
        over = mutate("minimal", base, "x" * 5000)

        self.assertNotIn("chatgpt-instructions-free-length", rules(free))
        self.assertIn("chatgpt-instructions-free-length", rules(paid))
        self.assertNotIn("chatgpt-instructions-length", rules(paid))
        self.assertIn("chatgpt-instructions-length", rules(over))

    def test_instruction_findings_are_soft(self):
        package = mutate("minimal", "Read the file", "x" * 6000)

        self.assertEqual(
            findings(package)["chatgpt-instructions-length"].severity, Severity.SOFT
        )

    def test_render_exports_the_skill_folder_and_the_instructions(self):
        package = load("valid", "full")

        rendered = get("chatgpt").render(package)

        self.assertEqual(
            sorted(rendered),
            [
                "custom-instructions.txt",
                "skill/SKILL.md",
                "skill/references/checklist.md",
            ],
        )
        self.assertEqual(rendered["skill/SKILL.md"], package["SKILL.md"])

    def test_instructions_are_the_description_and_the_body(self):
        rendered = get("chatgpt").render(load("valid", "minimal"))
        text = rendered["custom-instructions.txt"].decode()

        self.assertTrue(text.startswith("Extract text and tables from PDF files."))
        self.assertIn("# PDF processing", text)
        self.assertNotIn("---", text)
        self.assertNotIn("name:", text)

    def test_there_is_no_on_disk_install(self):
        with self.assertRaises(ActionPlatformError):
            get("chatgpt").install_path("user", "pdf-processing")

        with self.assertRaises(ActionPlatformError):
            get("chatgpt").install_path("project", "pdf-processing", Path("/repo"))


if __name__ == "__main__":
    unittest.main()
