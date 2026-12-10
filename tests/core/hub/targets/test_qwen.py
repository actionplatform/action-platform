import unittest
from pathlib import Path

from action_platform.core.hub.lint.models import Severity
from action_platform.core.hub.targets import get

FIXTURES = Path(__file__).parent / "fixtures" / "qwen"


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
    return {f.rule: f for f in get("qwen").validate(package, slug)}


def rules(package, slug=None):
    return set(findings(package, slug))


def hard_rules(package):
    return {
        finding.rule
        for finding in get("qwen").validate(package)
        if finding.severity is Severity.HARD
    }


class QwenValidTest(unittest.TestCase):
    def test_minimal_skill_has_no_findings(self):
        self.assertEqual(get("qwen").validate(load("valid", "minimal")), [])

    def test_full_skill_has_no_findings(self):
        self.assertEqual(get("qwen").validate(load("valid", "full")), [])


class QwenInvalidTest(unittest.TestCase):
    def test_missing_skill_md(self):
        self.assertEqual(hard_rules(load("invalid", "no-skill-md")), {"qwen-skill-md"})

    def test_missing_frontmatter(self):
        self.assertIn("qwen-frontmatter", hard_rules(load("invalid", "no-frontmatter")))

    def test_empty_description(self):
        self.assertIn(
            "qwen-description-present",
            hard_rules(load("invalid", "description-empty")),
        )

    def test_name_with_whitespace(self):
        self.assertEqual(
            hard_rules(load("invalid", "name-spaces")), {"qwen-name-chars"}
        )

    def test_missing_name(self):
        self.assertEqual(
            hard_rules(load("invalid", "name-missing")), {"qwen-name-present"}
        )

    def test_priority_must_be_a_number(self):
        self.assertEqual(
            hard_rules(load("invalid", "priority-text")), {"qwen-priority"}
        )

    def test_priority_accepts_finite_numbers(self):
        for value in ("5", "-2", "1.5"):
            package = mutate("minimal", "\n---\n", f"\npriority: {value}\n---\n")

            self.assertNotIn("qwen-priority", rules(package))

    def test_priority_rejects_infinity(self):
        package = mutate("minimal", "\n---\n", "\npriority: .inf\n---\n")

        self.assertIn("qwen-priority", rules(package))

    def test_qwen_name_characters_are_wider_than_the_standard(self):
        package = mutate("minimal", "pdf-processing", "Team_PDF:v1.2")

        self.assertNotIn("qwen-name-chars", rules(package))
        self.assertEqual(
            findings(package)["qwen-name-portable"].severity, Severity.SOFT
        )

    def test_portable_name_limit(self):
        ok = mutate("minimal", "pdf-processing", "a" * 64)
        over = mutate("minimal", "pdf-processing", "a" * 65)

        self.assertNotIn("qwen-name-portable", rules(ok))
        self.assertIn("qwen-name-portable", rules(over))
        self.assertEqual(hard_rules(over), set())

    def test_allowed_tools_is_ignored_by_qwen(self):
        package = mutate("minimal", "\n---\n", "\nallowed-tools: Read\n---\n")

        self.assertEqual(
            findings(package)["qwen-allowed-tools"].severity, Severity.SOFT
        )
        self.assertNotIn("qwen-allowed-tools", rules(load("valid", "full")))

    def test_qwen_keys_are_known(self):
        package = mutate(
            "minimal",
            "\n---\n",
            "\npaths: ['**/*.pdf']\nuser-invocable: false\nallowedTools: Read\n---\n",
        )

        self.assertEqual(rules(package), set())

    def test_name_differing_from_the_folder_is_a_soft_finding(self):
        package = load("valid", "minimal")

        self.assertNotIn("qwen-name-slug", rules(package, "pdf-processing"))
        self.assertNotIn("qwen-name-slug", rules(package))
        self.assertEqual(
            findings(package, "other")["qwen-name-slug"].severity, Severity.SOFT
        )

    def test_long_body_is_a_soft_finding(self):
        package = load("valid", "minimal")
        package["SKILL.md"] += b"line\n" * 500

        self.assertEqual(findings(package)["qwen-body-length"].severity, Severity.SOFT)

    def test_unknown_key_is_a_soft_finding(self):
        package = load("valid", "minimal")
        package["SKILL.md"] = package["SKILL.md"].replace(
            b"\n---\n", b"\nflavor: mint\n---\n", 1
        )

        self.assertEqual(findings(package)["qwen-unknown-keys"].severity, Severity.SOFT)

    def test_hub_keys_are_not_unknown(self):
        self.assertNotIn("qwen-unknown-keys", rules(load("valid", "full")))


class QwenLayoutTest(unittest.TestCase):
    def test_user_install_path(self):
        path = get("qwen").install_path("user", "pdf-processing")

        self.assertEqual(path, Path.home() / ".qwen" / "skills" / "pdf-processing")

    def test_project_install_path(self):
        path = get("qwen").install_path("project", "pdf-processing", Path("/repo"))

        self.assertEqual(path, Path("/repo/.qwen/skills/pdf-processing"))

    def test_render_keeps_the_canonical_folder(self):
        package = load("valid", "full")

        self.assertEqual(get("qwen").render(package), package)


if __name__ == "__main__":
    unittest.main()
