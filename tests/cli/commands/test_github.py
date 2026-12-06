from __future__ import annotations

import json

from typer.testing import CliRunner

from action_platform.cli.commands import github
from action_platform.providers.access.github import Org
from action_platform.remote import client
from action_platform.testing.github import FakeGitHub
from tests.support import TempCase


class Checks:
    def __init__(self, org: Org) -> None:
        self.org = org
        self.calls: list[tuple] = []

    def branch_protection(self, repo=None, organization=None, host=None):
        self.calls.append(("branch-protection", repo, organization, host))

        return self.org.branch_protection(repo)

    def set_repo_settings(
        self,
        delete_branch_on_merge=None,
        allow_auto_merge=None,
        repo=None,
        apply=False,
        organization=None,
        host=None,
    ):
        from action_platform.providers.access.github import RepoSettingsChange

        self.calls.append(
            ("set", delete_branch_on_merge, allow_auto_merge, repo, apply, host)
        )

        return self.org.plan_repo_settings(
            RepoSettingsChange(
                delete_branch_on_merge=delete_branch_on_merge,
                allow_auto_merge=allow_auto_merge,
            ),
            repo,
        )

    def repo_settings_default(self, organization=None):
        from action_platform.providers.access.github import RepoSettingsChange

        self.calls.append(("default", organization))

        return RepoSettingsChange(delete_branch_on_merge=True)

    def set_repo_settings_default(
        self, delete_branch_on_merge=None, allow_auto_merge=None, organization=None
    ):
        from action_platform.providers.access.github import RepoSettingsChange

        self.calls.append(("set-default", delete_branch_on_merge, allow_auto_merge))

        return RepoSettingsChange(
            delete_branch_on_merge=delete_branch_on_merge,
            allow_auto_merge=allow_auto_merge,
        )

    def repo_settings(self, repo=None, organization=None, host=None):
        self.calls.append(("repo-settings", repo, organization, host))

        return self.org.repo_settings(repo)


class GitHubCommandsTest(TempCase):
    def test_commands_print_the_models_as_json(self):
        fake = FakeGitHub()
        fake.repo("api")
        checks = Checks(Org(fake, "acme"))
        self.patch(client.Remote, "from_credentials", classmethod(lambda cls: checks))
        runner = CliRunner()

        protection = runner.invoke(github.app, ["branch-protection", "--repo", "api"])
        settings = runner.invoke(
            github.app, ["repo-settings", "--organization", "acme"]
        )

        self.assertEqual(json.loads(protection.output)["repos"][0]["repo"], "api")
        self.assertEqual(
            json.loads(settings.output)["repos"][0]["visibility"], "public"
        )
        self.assertEqual(
            checks.calls,
            [
                ("branch-protection", "api", None, None),
                ("repo-settings", None, "acme", None),
            ],
        )

    def test_set_is_a_dry_run_until_applied(self):
        fake = FakeGitHub()
        fake.repo("api")
        checks = Checks(Org(fake, "acme"))
        self.patch(client.Remote, "from_credentials", classmethod(lambda cls: checks))

        result = CliRunner().invoke(
            github.app, ["set", "--delete-branch-on-merge", "--repo", "api"]
        )

        self.assertEqual(result.exit_code, 0, result.output)
        self.assertEqual(json.loads(result.output)["repos"][0]["repo"], "api")
        self.assertEqual(checks.calls, [("set", True, None, "api", False, None)])

    def test_the_default_is_read_and_replaced(self):
        checks = Checks(Org(FakeGitHub(), "acme"))
        self.patch(client.Remote, "from_credentials", classmethod(lambda cls: checks))
        runner = CliRunner()

        read = runner.invoke(github.app, ["default"])
        replaced = runner.invoke(github.app, ["set-default", "--no-auto-merge"])

        self.assertEqual(json.loads(read.output)["delete_branch_on_merge"], True)
        self.assertEqual(json.loads(replaced.output)["allow_auto_merge"], False)
        self.assertEqual(
            checks.calls, [("default", None), ("set-default", None, False)]
        )
