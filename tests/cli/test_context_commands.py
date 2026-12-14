from __future__ import annotations

import json

import pytest
from typer.testing import CliRunner

from action_platform.cli.setup import app
from action_platform.core.flow import gitflow
from action_platform.remote import client
from action_platform.remote.schemas import (
    AppDetail,
    AppRemoval,
    Deployments,
    Job,
    JobLogs,
    NameMove,
    ProjectRow,
    Removed,
)
from tests.support import TempCase

PROJECT = ProjectRow(
    id="p1",
    name="Shop",
    slug="shop",
    apps=[{"id": "d1", "name": "orders", "registry_id": "r1"}],
)
NOTICE = "is now"
GONE = "the old name goes away in the next minor release"


class Platform:
    def __init__(self) -> None:
        self.calls: list[tuple] = []

    def projects(self, organization=None):
        return [PROJECT]

    def apps(self, organization=None):
        return []

    def deployments(self, project, app, **filters):
        self.calls.append(("deployments", project, app))
        self.filters = filters

        return Deployments(targets=[], deployments=[])

    def sync_deployments(self, project, app, **filters):
        self.calls.append(("sync", project, app))

        return Deployments(targets=[], deployments=[])

    def record_deployment(self, project, app, target, version, stage, url, _, ok):
        self.calls.append(("record", project, app, target, version, ok))

        return Deployments.model_validate(
            {
                "targets": [],
                "deployments": [
                    {
                        "id": "x",
                        "target": target,
                        "kind": "docker",
                        "version": version,
                        "status": "verified",
                        "executor": "manual",
                    }
                ],
            }
        ).deployments[0]

    def migrate_name(self, project, app, target, scope, dry_run):
        self.calls.append(("migrate-name", project, app, target, scope, dry_run))

        return NameMove(
            scope=scope,
            old_prefix="ap-acme-shop-orders",
            new_prefix="ap-acme-orders",
            targets=[
                {
                    "target": target,
                    "kind": "aws/lambda",
                    "version": "1.2.3",
                    "old": {"stack": "ap-acme-shop-orders-prod"},
                }
            ],
            dry_run=dry_run,
        )

    def job(self, id):
        self.calls.append(("job", id))

        return Job(id=id, kind="deploy", status="done")

    def job_logs(self, id, after=0):
        self.calls.append(("logs", id))

        return JobLogs(
            lines=[{"seq": 1, "at": "t", "line": "built"}],
            next=2,
            status="done",
            finished=True,
        )

    def app(self, id):
        self.calls.append(("app", id))

        return AppDetail(id=id, url="https://git.test/acme/orders")

    def removal(self, project, app, organization=None):
        self.calls.append(("removal", project, app))

        return AppRemoval(
            id=app,
            registry_id="r1",
            name="orders",
            lost=["3 scopes"],
            warnings=["no platform.toml"],
        )

    def remove_app(self, project, app, repository, organization=None):
        self.calls.append(("remove", project, app, repository))

        return Removed(removed=["orders"])

    def branch_protection(self, repo=None, organization=None, host=None):
        self.calls.append(("branch-protection", repo))

        return Job(id="x", kind="k", status="s")

    def repo_settings(self, repo=None, organization=None, host=None):
        self.calls.append(("repo-settings", repo))

        return Job(id="x", kind="k", status="s")

    def protection(self, project, app, refresh, organization=None):
        self.calls.append(("protection", project, app))

        return Job(id="x", kind="k", status="s")


class ContextCommandsTest(TempCase):
    def setUp(self):
        super().setUp()
        self.platform = Platform()
        self.patch(
            client.Remote, "from_credentials", classmethod(lambda cls: self.platform)
        )

    def run_cli(self, *args: str):
        return CliRunner(mix_stderr=False).invoke(app, list(args))

    def test_deployments_list_and_bare_deployments_read_the_same(self):
        bare = self.run_cli("deployments", "--app", "orders")
        listed = self.run_cli("deployments", "list", "--app", "orders")

        self.assertEqual((bare.exit_code, listed.exit_code), (0, 0))
        self.assertEqual(
            self.platform.calls,
            [("deployments", "p1", "d1"), ("deployments", "p1", "d1")],
        )

    def test_bare_deployments_takes_the_list_filters(self):
        result = self.run_cli(
            "deployments", "--app", "r1", "--limit", "3", "--stage", "prod"
        )

        self.assertEqual(result.exit_code, 0, result.output)
        self.assertEqual(
            self.platform.filters, {"limit": 3, "stage": "prod", "target": None}
        )

    def test_bare_deployments_keeps_the_sync_option(self):
        self.run_cli("deployments", "--app", "r1", "--sync")

        self.assertEqual(self.platform.calls, [("sync", "p1", "d1")])

    def test_deployments_record_records(self):
        result = self.run_cli("deployments", "record", "web", "1.3.0", "--app", "r1")

        self.assertEqual(result.exit_code, 0, result.output)
        self.assertIn("recorded web 1.3.0 verified", result.output)
        self.assertEqual(
            self.platform.calls, [("record", "p1", "d1", "web", "1.3.0", True)]
        )

    def test_deployments_migrate_is_a_dry_run_by_default(self):
        result = self.run_cli(
            "deployments", "migrate", "api", "--scope", "prod", "--app", "r1"
        )

        self.assertEqual(result.exit_code, 0, result.output)
        self.assertIn("ap-acme-shop-orders → ap-acme-orders", result.output)
        self.assertIn("run again with --migrate", result.output)
        self.assertEqual(
            self.platform.calls,
            [("migrate-name", "p1", "d1", "api", "prod", True)],
        )

    def test_deployments_migrate_migrates_when_asked(self):
        result = self.run_cli(
            "deployments",
            "migrate",
            "api",
            "--scope",
            "prod",
            "--app",
            "r1",
            "--migrate",
        )

        self.assertEqual(result.exit_code, 0, result.output)
        self.assertIn("migrated", result.output)
        self.assertEqual(self.platform.calls[-1][-1], False)

    def test_deployments_migrate_name_is_a_hidden_alias_with_a_notice(self):
        result = self.run_cli(
            "deployments", "migrate-name", "api", "--scope", "prod", "--app", "r1"
        )

        self.assertEqual(result.exit_code, 0, result.output)
        self.assertIn(
            "`deployments migrate-name` is now `deployments migrate`", result.stderr
        )

    def test_deploy_record_is_a_hidden_alias_with_a_notice(self):
        result = self.run_cli("deploy-record", "web", "1.3.0", "--app", "r1")

        self.assertEqual(result.exit_code, 0, result.output)
        self.assertIn("recorded web 1.3.0 verified", result.stdout)
        self.assertIn("`deploy-record` is now `deployments record`", result.stderr)
        self.assertIn(GONE, result.stderr)
        self.assertNotIn(NOTICE, result.stdout)

    def test_jobs_logs_prints_the_lines(self):
        result = self.run_cli("jobs", "logs", "j1")

        self.assertEqual(result.exit_code, 0, result.output)
        self.assertIn("built", result.stdout)
        self.assertIn("`jobs` is now `admin jobs`", result.stderr)
        self.assertEqual(self.platform.calls, [("logs", "j1")])

    def test_logs_is_no_longer_a_job_alias(self):
        result = self.run_cli("logs", "j1")

        self.assertNotEqual(result.exit_code, 0)
        self.assertEqual(self.platform.calls, [])

    def test_jobs_status_prints_the_job(self):
        result = self.run_cli("jobs", "status", "j1")

        self.assertEqual(result.exit_code, 0, result.output)
        self.assertEqual(json.loads(result.stdout)["status"], "done")
        self.assertEqual(self.platform.calls, [("job", "j1")])

    def test_host_settings_and_the_github_alias_run_the_same_check(self):
        new = self.run_cli("host", "settings", "repo-settings", "--repo", "api")
        old = self.run_cli("github", "repo-settings", "--repo", "api")

        self.assertEqual((new.exit_code, old.exit_code), (0, 0))
        self.assertEqual(new.stdout, old.stdout)
        self.assertEqual(new.stderr, "")
        self.assertIn("`github` is now `host settings`", old.stderr)
        self.assertIn(GONE, old.stderr)
        self.assertEqual(
            self.platform.calls, [("repo-settings", "api"), ("repo-settings", "api")]
        )

    def test_host_protection_and_the_protection_alias_run_the_same_check(self):
        new = self.run_cli("host", "protection", "status", "r1")
        old = self.run_cli("protection", "status", "r1")

        self.assertEqual((new.exit_code, old.exit_code), (0, 0))
        self.assertEqual(new.stderr, "")
        self.assertIn("`protection` is now `host protection`", old.stderr)
        self.assertEqual(
            self.platform.calls,
            [("protection", "p1", "d1"), ("protection", "p1", "d1")],
        )

    def test_the_aliases_stay_out_of_the_help(self):
        out = self.run_cli("--help").output

        for old in ("deploy-record", "github", "protection"):
            self.assertNotIn(f"│ {old}", out)

    def test_gitflow_rules_prints_the_rules_the_mcp_tool_returns(self):
        result = self.run_cli("gitflow", "rules")

        self.assertEqual(result.exit_code, 0, result.output)
        self.assertEqual(json.loads(result.stdout), gitflow.summary())

    def test_apps_get_takes_an_id(self):
        result = self.run_cli("apps", "get", "r1")

        self.assertEqual(result.exit_code, 0, result.output)
        self.assertEqual(json.loads(result.stdout)["id"], "r1")
        self.assertEqual(self.platform.calls, [("app", "r1")])

    def test_app_info_is_a_hidden_alias_with_a_notice(self):
        result = self.run_cli("app", "info", "r1")

        self.assertEqual(result.exit_code, 0, result.output)
        self.assertEqual(json.loads(result.stdout)["id"], "r1")
        self.assertIn("`app` is now `apps`", result.stderr)

    def test_apps_get_without_an_id_needs_a_registered_checkout(self):
        result = self.run_cli("apps", "get")

        self.assertNotEqual(result.exit_code, 0)
        self.assertIn("not an app on the platform", str(result.exception))
        self.assertEqual(self.platform.calls, [])

    def test_apps_remove_is_a_dry_run_by_default(self):
        result = self.run_cli("apps", "remove", "r1")

        self.assertEqual(result.exit_code, 0, result.output)
        self.assertIn("dry run", result.output)
        self.assertIn("loses 3 scopes", result.output)
        self.assertIn("no platform.toml", result.output)
        self.assertEqual(self.platform.calls, [("removal", "p1", "d1")])

    def test_app_remove_with_yes_removes_the_clone_only(self):
        result = self.run_cli("apps", "remove", "r1", "--yes")

        self.assertEqual(result.exit_code, 0, result.output)
        self.assertIn("removed orders", result.output)
        self.assertEqual(self.platform.calls, [("remove", "p1", "d1", False)])


class GitflowGroupTest(TempCase):
    def test_bare_gitflow_still_audits_and_audit_does_the_same(self):
        bare = CliRunner(mix_stderr=False).invoke(app, ["gitflow"])
        named = CliRunner(mix_stderr=False).invoke(app, ["gitflow", "audit"])

        self.assertEqual(bare.output, named.output)
        self.assertEqual(bare.exit_code, named.exit_code)
        self.assertIn("commit(s) checked", bare.output)


@pytest.mark.parametrize("name", ["deployments", "gitflow"])
def test_the_groups_that_kept_a_bare_form_run_without_a_subcommand(name):
    from typer.main import get_command

    group = get_command(app).commands[name]

    assert group.invoke_without_command is True
