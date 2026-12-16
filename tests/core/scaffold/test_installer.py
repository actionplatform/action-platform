"""action_platform.core.scaffold.installer — bringing an existing repository onto the platform."""

from __future__ import annotations

import subprocess
import sys
import unittest
from unittest import mock

from action_platform.core.flow.local.repository import Repository
from action_platform.core.scaffold import existing, installer
from action_platform.core.scaffold.installer import InstallError
from action_platform.core.scaffold.seed import seed
from tests.support import TempCase, git, install_templates


class InstallCase(TempCase):
    def setUp(self):
        super().setUp()
        self.templates = install_templates(self.tmp_path / "templates")
        self.setenv("ACTION_PLATFORM_TEMPLATES", str(self.templates))
        self.repo = self.tmp_path / "existing"
        self.repo.mkdir()
        git(self.repo, "init", "-q", "-b", "master")
        git(self.repo, "remote", "add", "origin", "git@github.com:acme/existing.git")
        (self.repo / "pyproject.toml").write_text(
            "[project]\nname = 'x'\n", encoding="utf-8"
        )
        (self.repo / ".github/workflows").mkdir(parents=True)
        (self.repo / ".github/workflows/code-quality.yml").write_text(
            "name: theirs\n", encoding="utf-8"
        )


class InstallTest(InstallCase):
    def test_creates_missing_keeps_existing(self):
        plan = installer.install(self.repo)

        self.assertEqual(plan.language, "python")
        self.assertIn("platform.toml", plan.created)
        self.assertIn(".code_quality/", plan.created)
        self.assertIn(".github/workflows/gitflow.yml", plan.created)
        self.assertIn(".github/workflows/code-quality.yml", plan.skipped)
        self.assertEqual(
            (self.repo / ".github/workflows/code-quality.yml").read_text(
                encoding="utf-8"
            ),
            "name: theirs\n",
        )
        manifest = (self.repo / "platform.toml").read_text(encoding="utf-8")
        self.assertIn('repo = "acme/existing"', manifest)
        self.assertIn('ci = "github"', manifest)
        self.assertIn('name = "existing"', manifest)
        self.assertTrue(plan.hooks_installed)
        self.assertTrue((self.repo / ".git/hooks/pre-commit").exists())
        self.assertIn(
            "-m action_platform hook pre-commit",
            (self.repo / ".git/hooks/pre-commit").read_text(encoding="utf-8"),
        )
        self.assertFalse((self.repo / ".git/hooks/gitflow.sh").exists())
        self.assertEqual(git(self.repo, "status", "--porcelain").count(".git/"), 0)

    def test_agents_md_states_the_dispatch_rule(self):
        installer.install(self.repo)
        text = (self.repo / "AGENTS.md").read_text(encoding="utf-8")

        self.assertIn("workflow_dispatch", text)
        self.assertIn("release: published", text)
        self.assertIn("push: tags", text)

    def test_a_workflow_started_by_a_release_is_reported_not_changed(self):
        workflow = self.repo / ".github/workflows/publish.yml"
        workflow.write_text(
            "on:\n  release:\n    types: [published]\n", encoding="utf-8"
        )

        plan = installer.install(self.repo, dry_run=True)

        self.assertTrue(
            any("publish.yml" in w and "release" in w for w in plan.warnings)
        )
        self.assertEqual(
            workflow.read_text(encoding="utf-8"),
            "on:\n  release:\n    types: [published]\n",
        )

    def test_a_dispatch_only_workflow_adds_no_trigger_warning(self):
        (self.repo / ".github/workflows/publish.yml").write_text(
            "on:\n  workflow_dispatch:\n", encoding="utf-8"
        )

        plan = installer.install(self.repo, dry_run=True)

        self.assertFalse(any("publish.yml" in w for w in plan.warnings))

    def test_adds_gitattributes_when_missing(self):
        plan = installer.install(self.repo)

        self.assertIn(".gitattributes", plan.created)
        text = (self.repo / ".gitattributes").read_text(encoding="utf-8")
        self.assertTrue(text.startswith("* text=auto eol=lf\n"))
        self.assertIn("*.png binary", text)
        self.assertIn("*.woff2 binary", text)

    def test_keeps_an_existing_gitattributes(self):
        (self.repo / ".gitattributes").write_text("*.txt -text\n", encoding="utf-8")

        plan = installer.install(self.repo)

        self.assertIn(".gitattributes", plan.skipped)
        self.assertNotIn(".gitattributes", plan.created)
        self.assertEqual(
            (self.repo / ".gitattributes").read_text(encoding="utf-8"),
            "*.txt -text\n",
        )

    def test_dry_run_writes_nothing(self):
        plan = installer.install(self.repo, dry_run=True)

        self.assertIn("platform.toml", plan.created)
        self.assertFalse((self.repo / "platform.toml").exists())

    def test_gitlab_ci_flag_and_platform_toml_ci(self):
        self.assertIn(
            ".gitlab-ci.yml", installer.install(self.repo, ci="gitlab").created
        )

        (self.repo / "platform.toml").write_text(
            '[project]\nname = "x"\nci = "gitlab"\nlanguage = "python"\n',
            encoding="utf-8",
        )
        plan = installer.install(self.repo)
        self.assertEqual(plan.ci, "gitlab")

    def test_not_a_git_repository(self):
        with self.assertRaisesRegex(InstallError, "not a git repository"):
            installer.install(self.tmp_path)

    def test_without_a_language_only_config_ci_and_hooks(self):
        bare = self.tmp_path / "nolang"
        bare.mkdir()
        git(bare, "init", "-q")

        plan = installer.install(bare)

        self.assertEqual(plan.language, "")
        self.assertIn("platform.toml", plan.created)
        self.assertFalse((bare / ".code_quality").exists())
        self.assertFalse((bare / ".github/workflows/code-quality.yml").exists())
        self.assertTrue((bare / ".github/workflows/gitflow.yml").exists())
        self.assertIn(
            'language = ""', (bare / "platform.toml").read_text(encoding="utf-8")
        )

    def scripts_repository(self):
        scripts = self.tmp_path / "scripts"
        fixtures = scripts / "tests" / "fixtures" / "elixir"
        fixtures.mkdir(parents=True)
        git(scripts, "init", "-q")
        (fixtures / "mix.exs").write_text("", encoding="utf-8")
        (fixtures / "app.ex").write_text("", encoding="utf-8")
        (scripts / "check.sh").write_text("#!/usr/bin/env bash\n", encoding="utf-8")

        return scripts

    def test_a_shell_repository_installs_without_a_language_template(self):
        scripts = self.scripts_repository()

        plan = installer.install(scripts, type_="automation")

        self.assertEqual(plan.language, "shell")
        self.assertEqual(plan.type, "automation")
        self.assertIn(
            "no quality config for shell: installed without .code_quality/ and the code-quality workflow",
            plan.warnings,
        )
        self.assertFalse((scripts / ".code_quality").exists())
        self.assertFalse((scripts / ".github/workflows/code-quality.yml").exists())
        self.assertTrue((scripts / ".github/workflows/gitflow.yml").exists())
        self.assertTrue(plan.hooks_installed)
        manifest = (scripts / "platform.toml").read_text(encoding="utf-8")
        self.assertIn('type = "automation"', manifest)
        self.assertIn('language = "shell"', manifest)

    def test_shell_requested_installs_without_a_language_template(self):
        plan = installer.install(
            self.scripts_repository(), language="shell", dry_run=True
        )

        self.assertEqual(plan.language, "shell")
        self.assertNotIn(".code_quality/", plan.created)

    def test_a_detected_language_without_a_template_installs_without_its_config(self):
        scripts = self.scripts_repository()
        (scripts / "check.sh").unlink()
        (scripts / "lib.ex").write_text("", encoding="utf-8")

        plan = installer.install(scripts, dry_run=True)

        self.assertEqual(plan.language, "elixir")
        self.assertNotIn(".code_quality/", plan.created)
        self.assertIn(".github/workflows/gitflow.yml", plan.created)

    def test_a_requested_language_without_a_template_is_refused(self):
        with self.assertRaisesRegex(InstallError, "no template with language 'elixir'"):
            installer.install(
                self.scripts_repository(), language="elixir", dry_run=True
            )

    def test_type_empty_never_detects_nor_borrows_a_language(self):
        with (
            mock.patch.object(installer, "detect_language") as detected,
            mock.patch.object(installer, "_source_leaf") as borrowed,
        ):
            plan = installer.install(self.repo, type_="empty", dry_run=True)

        detected.assert_not_called()
        borrowed.assert_not_called()
        self.assertEqual(plan.language, "")
        self.assertEqual(plan.type, "empty")
        self.assertIn("platform.toml", plan.created)
        self.assertIn(".github/workflows/gitflow.yml", plan.created)
        self.assertNotIn(".code_quality/", plan.created)
        self.assertEqual(plan.warnings, [])

    def test_ci_none_writes_no_pipeline(self):
        bare = self.tmp_path / "noci"
        bare.mkdir()
        git(bare, "init", "-q")

        plan = installer.install(bare, ci="none")

        self.assertEqual(plan.ci, "none")
        self.assertFalse((bare / ".github").exists())
        self.assertFalse((bare / ".gitlab-ci.yml").exists())
        self.assertIn(
            'ci = "none"', (bare / "platform.toml").read_text(encoding="utf-8")
        )
        self.assertEqual(
            {f for f in plan.created if "/" in f or f.endswith(".yml")}, set()
        )

    def test_last_version_starts_at_zero_or_at_the_newest_tag(self):
        fresh = self.tmp_path / "fresh"
        fresh.mkdir()
        (fresh / "pyproject.toml").write_text(
            '[project]\nname = "fresh"\n', encoding="utf-8"
        )
        git(fresh, "init", "-q")
        installer.install(fresh)
        self.assertEqual(
            (fresh / "LAST_VERSION").read_text(encoding="utf-8"), "0.0.0\n"
        )

        tagged = self.tmp_path / "tagged"
        tagged.mkdir()
        (tagged / "pyproject.toml").write_text(
            '[project]\nname = "tagged"\n', encoding="utf-8"
        )
        git(tagged, "init", "-q")
        git(tagged, "commit", "-q", "--allow-empty", "-m", "chore: first")
        git(tagged, "tag", "v2.3.4")
        installer.install(tagged)
        self.assertEqual(
            (tagged / "LAST_VERSION").read_text(encoding="utf-8"), "2.3.4\n"
        )


class HooksTest(InstallCase):
    def test_own_hooks_are_refreshed(self):
        installer.install(self.repo)
        (self.repo / ".git/hooks/pre-commit").write_text(
            "# action-platform hook\nbroken", encoding="utf-8"
        )

        installer.install(self.repo)

        self.assertIn(
            "hook pre-commit",
            (self.repo / ".git/hooks/pre-commit").read_text(encoding="utf-8"),
        )

    def test_bash_hooks_of_an_earlier_install_are_replaced(self):
        hooks = self.repo / ".git/hooks"
        hooks.mkdir(exist_ok=True)
        (hooks / "commit-msg").write_text(
            '#!/usr/bin/env bash\n# action-platform hook\n. "$(dirname "$0")/gitflow.sh"\n',
            encoding="utf-8",
        )
        (hooks / "gitflow.sh").write_text("gitflow_check() { :; }\n", encoding="utf-8")

        plan = installer.install(self.repo)

        self.assertEqual(plan.hooks_preserved, [])
        self.assertIn(
            "hook commit-msg", (hooks / "commit-msg").read_text(encoding="utf-8")
        )
        self.assertFalse((hooks / "gitflow.sh").exists())
        self.assertFalse((hooks / "commit-msg.pre-action-platform").exists())

    @unittest.skipIf(
        sys.platform == "win32", "runs the hook script directly, which needs POSIX exec"
    )
    def test_existing_hooks_are_kept_and_chained(self):
        hooks = self.repo / ".git/hooks"
        hooks.mkdir(exist_ok=True)
        (hooks / "pre-commit").write_text(
            "#!/bin/sh\necho husky > .ran\n", encoding="utf-8"
        )
        (hooks / "pre-commit").chmod(0o755)

        plan = installer.install(self.repo)

        self.assertEqual(plan.hooks_preserved, ["pre-commit"])
        self.assertIn(
            "hook pre-commit", (hooks / "pre-commit").read_text(encoding="utf-8")
        )
        self.assertTrue(
            (hooks / "pre-commit.pre-action-platform")
            .read_text(encoding="utf-8")
            .startswith("#!/bin/sh")
        )

        git(self.repo, "checkout", "-q", "-b", "feature/9")
        subprocess.run([str(hooks / "pre-commit")], cwd=self.repo, check=True)
        self.assertEqual(
            (self.repo / ".ran").read_text(encoding="utf-8").strip(), "husky"
        )

        installer.install(self.repo)
        self.assertTrue(
            (hooks / "pre-commit.pre-action-platform")
            .read_text(encoding="utf-8")
            .startswith("#!/bin/sh")
        )

    def test_versioned_hooks_path_is_left_alone(self):
        (self.repo / ".husky").mkdir()
        (self.repo / ".husky" / "pre-commit").write_text(
            "#!/bin/sh\n", encoding="utf-8"
        )
        git(self.repo, "add", ".husky")
        git(self.repo, "commit", "-q", "-m", "chore: husky")
        git(self.repo, "config", "core.hooksPath", ".husky")

        plan = installer.install(self.repo)

        self.assertFalse(plan.hooks_installed)
        self.assertIn("versioned", plan.hooks_skipped or "")
        self.assertEqual(
            (self.repo / ".husky" / "pre-commit").read_text(encoding="utf-8"),
            "#!/bin/sh\n",
        )
        self.assertFalse((self.repo / ".git/hooks/gitflow.sh").exists())


class CiFollowsTheRemoteTest(TempCase):
    def test_a_gitlab_remote_gets_gitlab_ci(self):
        from tests.support import git, template_repo

        self.setenv(
            "ACTION_PLATFORM_TEMPLATES", str(template_repo(self.tmp_path / "official"))
        )
        repo = self.tmp_path / "svc"
        repo.mkdir()
        (repo / "pyproject.toml").write_text(
            '[project]\nname = "svc"\n', encoding="utf-8"
        )
        git(repo, "init", "-q", "-b", "main")
        git(repo, "remote", "add", "origin", "https://gitlab.com/acme/svc.git")
        git(repo, "add", "-A")
        git(repo, "commit", "-q", "-m", "chore: init")

        plan = installer.install(repo)

        self.assertEqual(plan.ci, "gitlab")
        self.assertIn(".gitlab-ci.yml", plan.created)
        self.assertFalse(any(".github" in f for f in plan.created))

    def test_a_kotlin_repository_installs_as_kotlin_with_the_java_config(self):
        from tests.support import template_repo

        self.setenv(
            "ACTION_PLATFORM_TEMPLATES",
            str(
                template_repo(
                    self.tmp_path / "official", stack="java", template="spring"
                )
            ),
        )
        repo = self.tmp_path / "svc"
        repo.mkdir()
        (repo / "build.gradle.kts").write_text(
            'plugins { kotlin("jvm") }', encoding="utf-8"
        )
        (repo / "Jenkinsfile").write_text("pipeline {}\n", encoding="utf-8")
        git(repo, "init", "-q", "-b", "main")

        plan = installer.install(repo, ci="jenkins")

        self.assertEqual(plan.language, "kotlin")
        self.assertIn(
            'language = "kotlin"', (repo / "platform.toml").read_text(encoding="utf-8")
        )
        self.assertIn(".code_quality/", plan.created)
        self.assertIn("apCheck(language: 'kotlin')", plan.ci_snippet)

    def wordpress_templates(self):
        import json

        from tests.support import template_repo

        root = template_repo(
            self.tmp_path / "official", stack="php", template="laravel"
        )
        leaf = root / "projects" / "plugin" / "wordpress" / "basic"
        slug = leaf / "{{cookiecutter.project_slug}}"
        (slug / ".code_quality").mkdir(parents=True)
        (slug / ".code_quality" / "phpcs.xml").write_text(
            "<ruleset/>", encoding="utf-8"
        )
        (leaf / "cookiecutter.json").write_text(
            json.dumps({"_language": "php"}), encoding="utf-8"
        )
        index = json.loads((root / "index.json").read_text(encoding="utf-8"))
        index["projects"].append({"id": "plugin/wordpress/basic"})
        (root / "index.json").write_text(json.dumps(index), encoding="utf-8")
        self.setenv("ACTION_PLATFORM_TEMPLATES", str(root))

    def php_repo(self, name: str):
        repo = self.tmp_path / name
        repo.mkdir()
        (repo / "composer.json").write_text("{}", encoding="utf-8")
        git(repo, "init", "-q", "-b", "main")

        return repo

    def test_a_wordpress_plugin_borrows_the_wordpress_config(self):
        self.wordpress_templates()
        repo = self.php_repo("my-plugin")
        (repo / "my-plugin.php").write_text(
            "<?php\n/**\n * Plugin Name: My Plugin\n */\n", encoding="utf-8"
        )

        plan = installer.install(repo, type_="plugin", ci="none")

        self.assertEqual(plan.language, "php")
        self.assertTrue((repo / ".code_quality" / "phpcs.xml").is_file())
        self.assertFalse((repo / ".code_quality" / "ruff.toml").exists())

    def test_a_wordpress_theme_is_recognised_by_its_stylesheet(self):
        self.wordpress_templates()
        repo = self.php_repo("my-theme")
        (repo / "style.css").write_text("/*\nTheme Name: Mine\n*/", encoding="utf-8")

        installer.install(repo, type_="theme", ci="none")

        self.assertTrue((repo / ".code_quality" / "phpcs.xml").is_file())

    def test_a_plain_php_repository_keeps_the_generic_config(self):
        self.wordpress_templates()
        repo = self.php_repo("service")

        installer.install(repo, ci="none")

        self.assertFalse((repo / ".code_quality" / "phpcs.xml").exists())
        self.assertTrue((repo / ".code_quality" / "ruff.toml").is_file())

    def test_a_java_manifest_is_kept(self):
        from tests.support import template_repo

        self.setenv(
            "ACTION_PLATFORM_TEMPLATES",
            str(
                template_repo(
                    self.tmp_path / "official", stack="java", template="spring"
                )
            ),
        )
        repo = self.tmp_path / "svc"
        repo.mkdir()
        (repo / "build.gradle.kts").write_text("", encoding="utf-8")
        (repo / "platform.toml").write_text(
            '[project]\nname = "svc"\nlanguage = "java"\n', encoding="utf-8"
        )
        git(repo, "init", "-q", "-b", "main")

        installer.install(repo)

        self.assertIn(
            'language = "java"', (repo / "platform.toml").read_text(encoding="utf-8")
        )

    def test_a_bitbucket_remote_gets_bitbucket_pipelines(self):
        from tests.support import git, template_repo

        self.setenv(
            "ACTION_PLATFORM_TEMPLATES", str(template_repo(self.tmp_path / "official"))
        )
        repo = self.tmp_path / "svc"
        repo.mkdir()
        (repo / "pyproject.toml").write_text(
            '[project]\nname = "svc"\n', encoding="utf-8"
        )
        git(repo, "init", "-q", "-b", "main")
        git(repo, "remote", "add", "origin", "https://bitbucket.org/acme/svc.git")
        git(repo, "add", "-A")
        git(repo, "commit", "-q", "-m", "chore: init")

        plan = installer.install(repo)

        self.assertEqual(plan.ci, "bitbucket")
        self.assertIn("bitbucket-pipelines.yml", plan.created)


class ExistingCiTest(InstallCase):
    def setUp(self):
        super().setUp()
        (self.repo / ".github/workflows/code-quality.yml").unlink()
        (self.repo / ".github/workflows").rmdir()
        (self.repo / ".github").rmdir()

    def test_a_jenkinsfile_keeps_github_workflows_out(self):
        (self.repo / "Jenkinsfile").write_text("pipeline {}\n", encoding="utf-8")

        plan = installer.install(self.repo, dry_run=True)

        self.assertEqual(plan.ci, "jenkins")
        self.assertEqual(plan.detected_ci, ["jenkins"])
        self.assertEqual(plan.warnings, [])
        self.assertEqual(
            (self.repo / "Jenkinsfile").read_text(encoding="utf-8"), "pipeline {}\n"
        )
        self.assertFalse(any(".github" in f for f in plan.created))

    def test_a_kept_jenkinsfile_gets_the_stages_that_run_the_checks(self):
        (self.repo / "Jenkinsfile").write_text("pipeline {}\n", encoding="utf-8")

        plan = installer.install(self.repo, dry_run=True)

        self.assertIn("ci-jenkins@v1", plan.ci_snippet)
        self.assertIn("apCheck(language: 'python')", plan.ci_snippet)
        self.assertIn("apConventionalCommit()", plan.ci_snippet)
        self.assertIn("apGitflow()", plan.ci_snippet)
        self.assertEqual(
            installer.install(self.repo, ci="github", dry_run=True).ci_snippet, ""
        )

    def test_gitlab_and_bitbucket_files_are_detected(self):
        (self.repo / ".gitlab-ci.yml").write_text("stages: []\n", encoding="utf-8")
        self.assertEqual(installer.install(self.repo, dry_run=True).ci, "gitlab")

        (self.repo / ".gitlab-ci.yml").unlink()
        (self.repo / "bitbucket-pipelines.yml").write_text(
            "pipelines: {}\n", encoding="utf-8"
        )
        self.assertEqual(installer.install(self.repo, dry_run=True).ci, "bitbucket")

    def test_two_cis_need_a_choice(self):
        (self.repo / "Jenkinsfile").write_text("pipeline {}\n", encoding="utf-8")
        (self.repo / ".github/workflows").mkdir(parents=True)
        (self.repo / ".github/workflows/deploy.yaml").write_text(
            "on: push\n", encoding="utf-8"
        )

        with self.assertRaisesRegex(InstallError, "Jenkinsfile, .github/workflows"):
            installer.install(self.repo, dry_run=True)

        plan = installer.install(self.repo, ci="jenkins", dry_run=True)
        self.assertEqual(plan.ci, "jenkins")
        self.assertEqual(
            plan.warnings,
            [
                ".github/workflows found; installing jenkins CI files runs a second CI next to it"
            ],
        )

    def test_the_flag_wins_with_a_warning(self):
        (self.repo / "Jenkinsfile").write_text("pipeline {}\n", encoding="utf-8")

        plan = installer.install(self.repo, ci="github", dry_run=True)

        self.assertEqual(plan.ci, "github")
        self.assertIn(".github/workflows/gitflow.yml", plan.created)
        self.assertIn("Jenkinsfile found", plan.warnings[0])
        self.assertEqual(
            installer.install(self.repo, ci="none", dry_run=True).warnings, []
        )

    def test_platform_toml_ci_wins_over_files(self):
        (self.repo / ".github/workflows").mkdir(parents=True)
        (self.repo / ".github/workflows/build.yml").write_text(
            "on: push\n", encoding="utf-8"
        )
        (self.repo / "Jenkinsfile").write_text("pipeline {}\n", encoding="utf-8")
        (self.repo / "platform.toml").write_text(
            '[project]\nname = "x"\nci = "jenkins"\nlanguage = "python"\n',
            encoding="utf-8",
        )

        plan = installer.install(self.repo, dry_run=True)

        self.assertEqual(plan.ci, "jenkins")
        self.assertFalse(any(".github" in f for f in plan.created))


class SourceHostTest(unittest.TestCase):
    def test_remotes(self):
        cases = {
            "git@github.com:acme/app.git": ("github", "acme/app", ""),
            "https://github.com/acme/app": ("github", "acme/app", ""),
            "https://gitlab.com/acme/group/app.git": (
                "gitlab",
                "acme/group/app",
                "",
            ),
            "git@gitlab.example.com:team/app.git": (
                "gitlab",
                "team/app",
                "https://gitlab.example.com",
            ),
            "ssh://git@bitbucket.org/acme/app.git": ("bitbucket", "acme/app", ""),
            "https://git.example.com/acme/app.git": ("", "", ""),
            "": ("", "", ""),
        }

        for remote, expected in cases.items():
            self.assertEqual(existing.source_host_of(remote), expected, remote)

    def test_platform_toml_names_a_self_hosted_gitlab(self):
        repo = mock.Mock()
        repo.remote_url.return_value = "https://gitlab.example.com/team/app.git"

        text = installer._platform_toml(repo, "web", "python", "gitlab")

        self.assertIn(
            '[source_host]\nkind = "gitlab"\nrepo = "team/app"\nbase_url = "https://gitlab.example.com"\n',
            text,
        )


class SeedVersionTest(TempCase):
    def setUp(self):
        super().setUp()
        self.repo = self.tmp_path / "repo"
        self.repo.mkdir()
        git(self.repo, "init", "-q", "-b", "main")
        git(self.repo, "commit", "-q", "--allow-empty", "-m", "chore: first")

    def seed(self, *tags: str) -> str:
        for tag in tags:
            git(self.repo, "tag", tag)

        return seed(Repository(self.repo))[0].version

    def test_never_released(self):
        self.assertEqual(self.seed(), "0.0.0")
        self.assertEqual(self.seed("latest", "api/v1.0.0", "release-2"), "0.0.0")

    def test_unprefixed_tags(self):
        self.assertEqual(self.seed("1.2.3", "1.10.0", "1.9.9"), "1.10.0")

    def test_mixed_prefixes(self):
        self.assertEqual(self.seed("v3.4.1", "3.4.2"), "3.4.2")

    def test_a_pre_release_counts_until_a_stable_follows_it(self):
        self.assertEqual(
            self.seed("v1.9.0", "v2.0.0-rc.1", "v2.0.0-rc.2"), "2.0.0-rc.2"
        )
        self.assertEqual(self.seed("v2.0.0"), "2.0.0")

    def test_pre_releases_compare_numerically(self):
        self.assertEqual(self.seed("v2.0.0-rc.2", "v2.0.0-rc.10"), "2.0.0-rc.10")

    def test_tags_off_the_current_branch_count(self):
        git(self.repo, "checkout", "-q", "-b", "develop")
        git(self.repo, "commit", "-q", "--allow-empty", "-m", "feat: x")
        git(self.repo, "checkout", "-q", "main")
        git(self.repo, "commit", "-q", "--allow-empty", "-m", "fix: y")
        git(self.repo, "tag", "v1.4.0")
        git(self.repo, "checkout", "-q", "develop")

        self.assertEqual(self.seed(), "1.4.0")


class SeedSourcesTest(TempCase):
    def setUp(self):
        super().setUp()
        self.repo = self.tmp_path / "repo"
        self.repo.mkdir()
        git(self.repo, "init", "-q", "-b", "main")
        git(self.repo, "commit", "-q", "--allow-empty", "-m", "chore: first")

    def seed(self, **kwargs):
        return seed(Repository(self.repo), **kwargs)

    def test_a_manifest_seeds_when_there_are_no_tags(self):
        (self.repo / "pyproject.toml").write_text(
            '[project]\nname = "x"\nversion = "3.4.2"\n', encoding="utf-8"
        )

        found, warnings = self.seed()

        self.assertEqual((found.version, found.source), ("3.4.2", "pyproject.toml"))
        self.assertEqual(warnings, [])

    def test_package_json_and_cargo_toml(self):
        (self.repo / "package.json").write_text(
            '{\n  "name": "x",\n  "version": "1.0.4"\n}\n', encoding="utf-8"
        )
        self.assertEqual(self.seed()[0].source, "package.json")

        (self.repo / "package.json").unlink()
        (self.repo / "Cargo.toml").write_text(
            '[package]\nname = "x"\nversion = "0.9.1"\n', encoding="utf-8"
        )
        self.assertEqual(self.seed()[0].version, "0.9.1")

    def test_a_changelog_heading_seeds_last(self):
        (self.repo / "CHANGELOG.md").write_text(
            "# Changelog\n\n## [Unreleased]\n\n## [2.1.0] - 2026-01-01\n\n## [2.0.0]\n",
            encoding="utf-8",
        )

        found, _ = self.seed()

        self.assertEqual((found.version, found.source), ("2.1.0", "CHANGELOG.md"))

    def test_tags_and_manifest_disagreeing_take_the_higher_with_a_warning(self):
        git(self.repo, "tag", "v3.4.1")
        (self.repo / "pyproject.toml").write_text(
            '[project]\nversion = "3.4.2"\n', encoding="utf-8"
        )

        found, warnings = self.seed()

        self.assertEqual((found.version, found.source), ("3.4.2", "pyproject.toml"))
        self.assertIn(
            "pyproject.toml declares 3.4.2 and the newest release is tag v3.4.1",
            warnings[0],
        )

        (self.repo / "pyproject.toml").write_text(
            '[project]\nversion = "3.4.1"\n', encoding="utf-8"
        )
        self.assertEqual(self.seed(), (self.seed()[0], []))
        self.assertEqual(self.seed()[0].source, "tag v3.4.1")

    def test_component_tags_seed_their_component(self):
        from action_platform.core.release.components import Component

        for tag in ("v1.0.0", "api/v2.3.0", "api/v2.10.0", "web/v9.0.0"):
            git(self.repo, "tag", tag)

        found, _ = self.seed(component=Component(name="api", path="apps/api"))

        self.assertEqual(
            (found.file, found.version, found.source),
            ("apps/api/LAST_VERSION", "2.10.0", "tag api/v2.10.0"),
        )
        self.assertEqual(self.seed()[0].version, "1.0.0")

    def test_an_explicit_version_wins(self):
        git(self.repo, "tag", "v1.0.0")

        self.assertEqual(self.seed(version="v4.0.0")[0].version, "4.0.0")
        self.assertEqual(self.seed(version="4.0.0")[0].source, "--version")

        with self.assertRaises(ValueError):
            self.seed(version="four")


class SeedInThePlanTest(InstallCase):
    def test_the_plan_names_each_seed_and_its_source(self):
        (self.repo / "pyproject.toml").write_text(
            '[project]\nname = "x"\nversion = "3.4.2"\n', encoding="utf-8"
        )
        (self.repo / "platform.toml").write_text(
            '[project]\nname = "x"\nlanguage = "python"\n\n[components.web]\npath = "apps/web"\n',
            encoding="utf-8",
        )
        git(self.repo, "commit", "-q", "--allow-empty", "-m", "chore: first")
        git(self.repo, "tag", "web/v0.5.0")

        plan = installer.install(self.repo, dry_run=True)

        self.assertEqual(
            [str(s) for s in plan.seeds],
            [
                "LAST_VERSION 3.4.2 from pyproject.toml",
                "apps/web/LAST_VERSION 0.5.0 from tag web/v0.5.0",
            ],
        )
        self.assertIn("apps/web/LAST_VERSION", plan.created)

    def test_version_overrides_and_a_bad_one_is_refused(self):
        plan = installer.install(self.repo, dry_run=True, version="7.1.0")
        self.assertEqual(str(plan.seeds[0]), "LAST_VERSION 7.1.0 from --version")

        with self.assertRaisesRegex(InstallError, "not a version"):
            installer.install(self.repo, dry_run=True, version="latest")

    def test_a_changelog_in_another_style_is_named(self):
        (self.repo / "CHANGELOG.md").write_text(
            "# Changelog\n\n## [Unreleased]\n\n## [1.0.0]\n", encoding="utf-8"
        )

        plan = installer.install(self.repo, dry_run=True)

        self.assertIn(
            "CHANGELOG.md starts with '## [Unreleased]'; release adds its entries above it as '## vX.Y.Z — date'",
            plan.warnings,
        )
        self.assertEqual(str(plan.seeds[0]), "LAST_VERSION 1.0.0 from CHANGELOG.md")

        (self.repo / "CHANGELOG.md").write_text(
            "# Changelog\n\n## v1.0.0 — 2026-01-01\n", encoding="utf-8"
        )
        self.assertEqual(installer.install(self.repo, dry_run=True).warnings, [])
