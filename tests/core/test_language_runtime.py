from __future__ import annotations

import unittest
from datetime import date

from action_platform.core.language_runtime import (
    RuntimeVersion,
    configured,
    declared,
    runtime_status,
)

LAMBDA = [
    RuntimeVersion("python3.12", "python", "Python 3.12", date(2028, 10, 31)),
    RuntimeVersion("python3.13", "python", "Python 3.13", date(2029, 6, 30)),
]
TODAY = date(2026, 11, 29)


class Files:
    def __init__(self, files: dict[str, str]) -> None:
        self.files = files

    def read_text(self, path: str) -> str | None:
        return self.files.get(path)


class DeclaredTest(unittest.TestCase):
    def test_each_language_reads_its_own_files(self):
        cases = [
            ("python", {".python-version": "3.12.4\n"}, "3.12"),
            (
                "python",
                {"pyproject.toml": '[project]\nrequires-python = ">=3.11"\n'},
                "3.11",
            ),
            ("node", {"package.json": '{"engines": {"node": ">=22"}}'}, "22"),
            ("node", {".nvmrc": "v20.11.0\n"}, "20.11"),
            ("java", {"pom.xml": "<java.version>21</java.version>"}, "21"),
            ("kotlin", {"build.gradle.kts": "jvmToolchain(17)"}, "17"),
            ("csharp", {"global.json": '{"sdk": {"version": "10.0.100"}}'}, "10.0"),
            ("ruby", {"Gemfile": 'ruby "~> 3.3"\n'}, "3.3"),
        ]

        for language, files, wanted in cases:
            with self.subTest(language=language, files=files):
                self.assertEqual(declared(Files(files), language), wanted)

    def test_a_language_without_a_reader_declares_nothing(self):
        self.assertIsNone(declared(Files({"go.mod": "go 1.22"}), "go"))

    def test_the_setting_comes_from_the_project_table(self):
        self.assertEqual(
            configured({"project": {"runtime": "python3.12"}}), "python3.12"
        )
        self.assertIsNone(configured({"project": {"runtime": ""}}))
        self.assertIsNone(configured({}))


class StatusTest(unittest.TestCase):
    def status(self, runtime, files, supported=LAMBDA, today=TODAY):
        return runtime_status(
            "python", runtime, Files(files), supported, "aws/lambda", today
        )

    def test_unset_says_nothing(self):
        found = self.status(None, {".python-version": "3.12"})

        self.assertEqual(found.status, "unset")
        self.assertEqual(found.declared, "3.12")
        self.assertEqual(found.checks, [])

    def test_a_listed_runtime_at_the_declared_version_is_ok(self):
        found = self.status("python3.13", {".python-version": "3.12"})

        self.assertEqual(found.status, "ok")
        self.assertTrue(all(c.ok for c in found.checks))
        self.assertEqual({c.target for c in found.checks}, {"aws/lambda"})

    def test_a_runtime_the_target_does_not_run_is_unsupported(self):
        found = self.status("python3.9", {})
        check = next(c for c in found.checks if c.id == "runtime.supported")

        self.assertEqual(found.status, "unsupported")
        self.assertTrue(check.blocking)
        self.assertIn("python3.12, python3.13", check.detail)

    def test_a_repository_newer_than_the_runtime_is_a_mismatch(self):
        found = self.status("python3.12", {".python-version": "3.13"})
        check = next(c for c in found.checks if c.id == "runtime.declared")

        self.assertEqual(found.status, "mismatch")
        self.assertTrue(check.blocking)

    def test_a_runtime_close_to_its_deprecation_warns(self):
        found = self.status("python3.12", {}, today=date(2028, 6, 1))
        check = next(c for c in found.checks if c.id == "runtime.deprecation")

        self.assertEqual(found.status, "deprecating")
        self.assertFalse(check.blocking)
        self.assertIn("is deprecated on 2028-10-31", check.detail)

    def test_a_target_that_runs_any_only_checks_the_declared_version(self):
        found = self.status("python3.11", {".python-version": "3.12"}, supported=None)

        self.assertEqual([c.id for c in found.checks], ["runtime.declared"])
        self.assertEqual(found.status, "mismatch")

    def test_the_row_serializes_its_deprecation_date(self):
        self.assertEqual(
            LAMBDA[0].as_dict(),
            {
                "id": "python3.12",
                "language": "python",
                "label": "Python 3.12",
                "deprecates": "2028-10-31",
            },
        )


if __name__ == "__main__":
    unittest.main()
