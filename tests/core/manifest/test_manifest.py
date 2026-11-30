"""action_platform.core.manifest — platform.toml bookkeeping without touching the rest of the file."""

from __future__ import annotations

import unittest

import tomllib

from action_platform.core.exception import TemplateError
from action_platform.core.manifest import (
    Manifest,
    check_owner,
    check_repo,
    read_platform,
    toml_str,
    write_deploy_target,
    write_service,
    write_source_host,
)
from action_platform.core.manifest.manifest import dump_toml
from tests.support import TempCase

BASE = '[project]\nname = "x"\ntype = "web"\nlanguage = "python"\n'


class DeployTargetTest(TempCase):
    def test_appends_deploy_section(self):
        path = self.tmp_path / "platform.toml"
        path.write_text(BASE, encoding="utf-8")

        write_deploy_target(path, "aws/lambda")

        self.assertTrue(
            path.read_text(encoding="utf-8").endswith(
                '\n[deploy]\ntarget = "aws/lambda"\n'
            )
        )
        self.assertEqual(read_platform(self.tmp_path)["language"], "python")

    def test_replaces_existing_target(self):
        path = self.tmp_path / "platform.toml"
        path.write_text(BASE + '\n[deploy]\ntarget = "docker"\n', encoding="utf-8")

        write_deploy_target(path, "aws/lambda")

        self.assertEqual(path.read_text(encoding="utf-8").count("[deploy]"), 1)
        self.assertIn('target = "aws/lambda"', path.read_text(encoding="utf-8"))
        self.assertNotIn('target = "docker"', path.read_text(encoding="utf-8"))

    def test_fields_replace_the_short_form_target_with_the_whole_entry(self):
        path = self.tmp_path / "platform.toml"
        path.write_text(
            BASE
            + '\n[deploy]\ntarget = "aws/lambda"\nregion = "us-east-1"\n\n[services]\n',
            encoding="utf-8",
        )

        Manifest(path).set_deploy_target(
            "docker",
            {
                "image": "ghcr.io/acme/app",
                "run_by": "github_actions",
                "workflow": "deploy.yml",
            },
        )

        data = tomllib.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(
            data["deploy"],
            {
                "targets": [
                    {
                        "name": "docker",
                        "kind": "docker",
                        "run_by": "github_actions",
                        "image": "ghcr.io/acme/app",
                        "workflow": "deploy.yml",
                        "overlay": True,
                    }
                ]
            },
        )
        self.assertEqual(data["services"], {})
        self.assertEqual(data["project"]["language"], "python")
        self.assertLess(
            path.read_text(encoding="utf-8").index("[deploy]"),
            path.read_text(encoding="utf-8").index("[services]"),
        )

    def test_fields_keep_the_other_targets(self):
        path = self.tmp_path / "platform.toml"
        path.write_text(
            BASE
            + '\n[[deploy.targets]]\nname = "pypi"\nkind = "pypi"\nrun_by = "github_actions"\n'
            + 'workflow = "publish.yml"\npackage = "x"\n\n[[deploy.targets]]\n'
            + 'name = "docker"\nkind = "docker"\n',
            encoding="utf-8",
        )

        Manifest(path).set_deploy_target("docker", {"image": "ghcr.io/acme/x"})

        targets = tomllib.loads(path.read_text(encoding="utf-8"))["deploy"]["targets"]
        self.assertEqual([t["name"] for t in targets], ["pypi", "docker"])
        self.assertEqual(targets[1]["image"], "ghcr.io/acme/x")
        self.assertEqual(targets[0]["package"], "x")

    def test_platform_run_fields_stay_in_the_short_form(self):
        path = self.tmp_path / "platform.toml"
        path.write_text(BASE, encoding="utf-8")

        Manifest(path).set_deploy_target("docker", {"image": "ghcr.io/acme/x"})

        self.assertEqual(
            tomllib.loads(path.read_text(encoding="utf-8"))["deploy"],
            {"target": "docker", "image": "ghcr.io/acme/x"},
        )


class ServicesTest(TempCase):
    def test_upserts_within_the_table(self):
        path = self.tmp_path / "platform.toml"
        path.write_text(BASE + '\n[deploy]\ntarget = "docker"\n', encoding="utf-8")

        write_service(path, "postgres", "docker")
        write_service(path, "redis", "docker")
        write_service(path, "postgres", "aws-rds")

        text = path.read_text(encoding="utf-8")
        self.assertEqual(text.count("[services]"), 1)
        self.assertIn('postgres = "aws-rds"', text)
        self.assertNotIn('postgres = "docker"', text)
        self.assertIn('redis = "docker"', text)
        self.assertIn('target = "docker"', text)


class SourceHostTest(TempCase):
    def test_replaces_and_adds(self):
        path = self.tmp_path / "platform.toml"
        path.write_text(
            BASE
            + '\n[source_host]\nkind = "github"\nrepo = "a/b"\n\n[release]\nstrategy = "semver"\n',
            encoding="utf-8",
        )

        write_source_host(path, "gitlab", "grp/b", "https://gitlab.example.com")

        text = path.read_text(encoding="utf-8")
        self.assertEqual(text.count("[source_host]"), 1)
        self.assertIn('kind = "gitlab"', text)
        self.assertIn('repo = "grp/b"', text)
        self.assertIn('base_url = "https://gitlab.example.com"', text)
        self.assertNotIn('kind = "github"', text)
        self.assertIn('[release]\nstrategy = "semver"', text)

        plain = self.tmp_path / "plain.toml"
        plain.write_text(BASE, encoding="utf-8")
        write_source_host(plain, "bitbucket", "ws/x")
        self.assertTrue(
            plain.read_text(encoding="utf-8").endswith(
                '\n[source_host]\nkind = "bitbucket"\nrepo = "ws/x"\n'
            )
        )


class ProjectTest(TempCase):
    def test_replaces_and_adds_keys_of_project_only(self):
        path = self.tmp_path / "platform.toml"
        original = (
            "# managed by the platform\n"
            '[project]\nname = "docs"\ntype  =  "docs"\nci = "none"\n'
            'language = "python"\n\n[source_host]\nkind = "github"\nrepo = "a/b"\n\n'
            '[release]\nstrategy = "semver"\ntype = "keep"\n'
        )
        path.write_text(original, encoding="utf-8")

        Manifest(path).set_project({"type": "web", "ci": "github", "stack": "next"})

        text = path.read_text(encoding="utf-8")
        self.assertEqual(
            text,
            "# managed by the platform\n"
            '[project]\nname = "docs"\ntype = "web"\nci = "github"\n'
            'language = "python"\nstack = "next"\n\n[source_host]\nkind = "github"\nrepo = "a/b"\n\n'
            '[release]\nstrategy = "semver"\ntype = "keep"\n',
        )
        self.assertEqual(tomllib.loads(text)["release"]["type"], "keep")

    def test_adds_the_table_when_missing(self):
        path = self.tmp_path / "platform.toml"
        path.write_text('[release]\nstrategy = "semver"\n', encoding="utf-8")

        Manifest(path).set_project({"type": "worker"})

        data = tomllib.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(data["project"], {"type": "worker"})
        self.assertEqual(data["release"], {"strategy": "semver"})


class IdentityTest(TempCase):
    def setUp(self):
        super().setUp()
        self.path = self.tmp_path / "platform.toml"
        self.manifest = Manifest(self.path)

    def test_rename_escapes_the_new_name(self):
        self.path.write_text(BASE, encoding="utf-8")

        self.manifest.rename('my "shop"')

        self.assertEqual(self.manifest.project["name"], 'my "shop"')
        self.assertEqual(self.manifest.project["language"], "python")

    def test_set_owner_keeps_the_repository_name(self):
        self.path.write_text(
            BASE + '\n[source_host]\nkind = "github"\nrepo = "a/b"\n', encoding="utf-8"
        )

        self.manifest.set_owner("acme")

        self.assertEqual(self.manifest.source_host["repo"], "acme/b")

    def test_set_owner_without_source_host_changes_nothing(self):
        self.path.write_text(BASE, encoding="utf-8")

        self.manifest.set_owner("acme")

        self.assertEqual(self.path.read_text(encoding="utf-8"), BASE)

    def test_set_owner_is_validated(self):
        self.path.write_text(
            BASE + '\n[source_host]\nkind = "github"\nrepo = "a/b"\n', encoding="utf-8"
        )

        with self.assertRaises(TemplateError):
            self.manifest.set_owner('x"/')

    def test_set_description_goes_first_in_project(self):
        self.path.write_text(BASE, encoding="utf-8")

        self.manifest.set_description("line\nbreak")

        self.assertEqual(self.manifest.project["description"], "line\nbreak")
        self.assertTrue(
            self.path.read_text(encoding="utf-8").startswith("[project]\ndescription")
        )


class EscapingTest(TempCase):
    def test_toml_str_round_trips(self):
        for value in [
            "plain",
            'has "quote"',
            "line\nbreak",
            "back\\slash",
            "tab\there",
            "ctrl\x01x",
            'x"\n[deploy]\ntarget = "aws/lambda',
        ]:
            self.assertEqual(tomllib.loads(f"v = {toml_str(value)}\n")["v"], value)

    def test_writers_cannot_inject_tables(self):
        evil = 'x"\n[deploy]\ntarget = "aws/lambda'
        path = self.tmp_path / "platform.toml"
        path.write_text('[project]\nname = "demo"\n', encoding="utf-8")

        write_source_host(path, "github", "acme/orders")
        write_deploy_target(path, evil)

        data = tomllib.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(data["deploy"]["target"], evil)
        self.assertEqual(data["source_host"]["repo"], "acme/orders")

    def test_owner_and_repo_are_validated(self):
        path = self.tmp_path / "p.toml"
        path.write_text(BASE, encoding="utf-8")

        with self.assertRaises(TemplateError):
            write_source_host(path, "github", 'acme/or"ders')
        with self.assertRaises(TemplateError):
            check_owner("-x")
        with self.assertRaises(TemplateError):
            check_repo("just-a-name")


if __name__ == "__main__":
    unittest.main()


class DumpTomlTest(unittest.TestCase):
    def test_round_trips_the_tables_platform_toml_holds(self):
        data = {
            "project": {
                "name": "shop",
                "type": "web",
                "language": "python",
                "ci": "github",
            },
            "source_host": {"kind": "github", "repo": "acme/shop"},
            "release": {"strategy": "semver", "changelog": "conventional"},
            "deploy": {
                "target": "aws/lambda",
                "region": "us-east-1",
                "retries": 2,
                "quiet": True,
            },
            "services": {"cache": {"kind": "redis"}},
            "components": {"web": {"path": "apps/web"}, "api": {"path": "apps/api"}},
        }

        self.assertEqual(tomllib.loads(dump_toml(data)), data)

    def test_deploy_targets_round_trip_as_an_array_of_tables(self):
        data = {
            "project": {"name": "shop"},
            "deploy": {
                "region": "us-east-1",
                "targets": [
                    {"name": "a", "kind": "aws/lambda", "observe": False},
                    {"name": "b", "kind": "pypi", "stages": ["prod"]},
                ],
            },
        }

        text = dump_toml(data)

        self.assertIn("[[deploy.targets]]", text)
        self.assertEqual(tomllib.loads(text), data)

    def test_a_quote_in_a_value_stays_inside_the_string(self):
        text = dump_toml({"project": {"name": 'a "quoted" name'}})

        self.assertEqual(tomllib.loads(text)["project"]["name"], 'a "quoted" name')
