"""action_platform.mcp.server — the local tool surface and its read-only tools."""

from __future__ import annotations

import asyncio
import unittest
from unittest import mock

from tests.mcp.support import HAS_MCP, McpCase
from tests.support import TempCase, git, install_templates, repo_with_origin

if HAS_MCP:
    from action_platform.mcp import server


PLUGIN_PREFIXES = ("example_", "aws_lambda_")


class ToolSurfaceTest(McpCase):
    def test_tools_exposed(self):
        self.assertEqual(
            {name for name in self.tools() if not name.startswith(PLUGIN_PREFIXES)},
            {
                "capabilities",
                "mcp_doctor",
                "next_actions",
                "feedback_send",
                "list_matrix",
                "templates_list",
                "init_project",
                "projects_init",
                "install_platform",
                "projects_install",
                "push_project",
                "projects_push",
                "cloud_set",
                "apps_cloud",
                "service_add",
                "apps_service",
                "services_add",
                "project_info",
                "projects_get",
                "releases_create",
                "release",
                "deployments_create",
                "deploy",
                "deployments_rollback",
                "rollback",
                "diagnose",
                "apps_diagnose",
                "gitflow_rules",
                "branches_rules",
                "start_branch",
                "branches_start",
                "gitflow_audit",
                "branches_audit",
                "install_hooks",
                "projects_hooks",
                "propose_pull_request",
                "pull_requests_propose",
                "open_pull_request",
                "pull_requests_open",
                "push_branch",
                "branches_push",
                "branches_worktrees_remove",
                "scopes_list",
                "list_scopes",
                "scopes_get",
                "deployments_readiness",
                "readiness",
                "deployments_record",
                "record_deployment",
                "pipelines_runs",
                "ci_runs",
                "pipelines_get",
                "ci_run",
                "pipelines_logs",
                "ci_log",
                "pipelines_queue",
                "ci_queue",
            },
        )

    def test_cloud_and_service_name_what_the_matrix_offers(self):
        tools = self.tools()

        self.assertIn(
            "docker",
            tools["cloud_set"].input_schema["properties"]["cloud"]["description"],
        )
        self.assertIn(
            "postgres",
            tools["service_add"].input_schema["properties"]["service"]["description"],
        )

    def test_a_plugin_cloud_joins_the_cloud_description(self):
        import json

        from action_platform.core import extensions
        from action_platform.mcp import build

        overlays = self.tmp_path / "overlays"
        overlays.mkdir()
        (overlays / "index.json").write_text(
            json.dumps({"clouds": [{"id": "dokploy", "description": "Dokploy"}]}),
            encoding="utf-8",
        )
        plugins = mock.Mock()
        plugins.overlay_roots.return_value = [("dokploy", overlays)]

        with mock.patch.object(extensions, "current", return_value=plugins):
            server_ = build()

        tools = {t.name: t for t in asyncio.run(server_.list_tools())}
        description = tools["cloud_set"].input_schema["properties"]["cloud"][
            "description"
        ]

        self.assertIn("dokploy", description)
        self.assertIn("docker", description)

    def test_without_a_matrix_on_this_machine_list_matrix_is_named(self):
        from action_platform.mcp import build

        self.setenv("ACTION_PLATFORM_TEMPLATES", str(self.tmp_path / "missing"))
        tools = {t.name: t for t in asyncio.run(build().list_tools())}

        self.assertIn(
            "templates_list",
            tools["service_add"].input_schema["properties"]["service"]["description"],
        )

    def test_job_logs_is_served_only_with_admin(self):
        self.assertNotIn("job_logs", self.tools())

        admin = {t.name: t for t in asyncio.run(server.build(admin=True).list_tools())}

        self.assertTrue(admin["job_logs"].annotations.read_only_hint)

    def test_irreversible_tools_are_flagged(self):
        tools = self.tools()

        self.assertTrue(tools["list_matrix"].annotations.read_only_hint)
        self.assertTrue(tools["project_info"].annotations.read_only_hint)
        self.assertTrue(tools["push_project"].annotations.open_world_hint)
        self.assertTrue(tools["deployments_rollback"].annotations.destructive_hint)
        self.assertFalse(tools["init_project"].annotations.destructive_hint)
        self.assertTrue(tools["start_branch"].annotations.open_world_hint)
        self.assertTrue(tools["open_pull_request"].annotations.open_world_hint)
        self.assertTrue(tools["propose_pull_request"].annotations.read_only_hint)
        self.assertTrue(tools["gitflow_audit"].annotations.read_only_hint)
        self.assertTrue(tools["gitflow_rules"].annotations.read_only_hint)
        self.assertFalse(tools["install_platform"].annotations.open_world_hint)
        self.assertFalse(tools["install_hooks"].annotations.destructive_hint)
        self.assertTrue(tools["scopes_list"].annotations.read_only_hint)
        self.assertTrue(tools["scopes_get"].annotations.read_only_hint)
        self.assertTrue(tools["deployments_readiness"].annotations.read_only_hint)
        self.assertTrue(tools["deployments_record"].annotations.open_world_hint)

    def test_dry_run_is_the_default_where_it_matters(self):
        tools = self.tools()

        for name in (
            "releases_create",
            "release",
            "deployments_create",
            "install_platform",
        ):
            self.assertIs(
                tools[name].input_schema["properties"]["dry_run"]["default"], True
            )

    def test_instructions_warn_before_reaching_out(self):
        self.assertIn("projects_push", self.server.instructions)
        self.assertIn("dry_run", self.server.instructions)


class ReadOnlyToolsTest(McpCase):
    def test_list_matrix(self):
        data = self.call("list_matrix")

        self.assertEqual(data["projects"][0]["template"], "fastapi")
        self.assertEqual(data["clouds"][0]["name"], "docker")
        self.assertEqual(data["services"][0]["providers"], ["docker"])
        self.assertIn("scope_kind", data["types"][0])

    def test_type_arguments_name_every_known_type(self):
        described = self.tools()["install_platform"].input_schema["properties"]["type"][
            "description"
        ]

        for type_ in ("static", "worker", "cli", "mobile", "desktop"):
            self.assertIn(type_, described)

    def test_project_info(self):
        project = self.tmp_path / "p"
        project.mkdir()
        (project / "platform.toml").write_text(
            '[project]\nname = "x"\ntype = "web"\nlanguage = "python"\n[source_host]\nkind = "github"\nrepo = "acme/x"\n',
            encoding="utf-8",
        )

        data = self.call("project_info", project=str(project))

        self.assertEqual(data["type"], "web")
        self.assertEqual(data["github_owner"], "acme")

    def test_scopes_list_reads_platform_toml(self):
        project = self.tmp_path / "p"
        project.mkdir()
        (project / "platform.toml").write_text(
            '[project]\nname = "x"\n\n[[scopes]]\nname = "dev"\ncriticality = "test"\n\n'
            '[[scopes]]\nname = "prod"\nkind = "job"\ncriticality = "high"\n',
            encoding="utf-8",
        )

        data = self.call("scopes_list", project=str(project))

        self.assertEqual(
            data["items"],
            [
                {"name": "dev", "kind": "web", "criticality": "test"},
                {"name": "prod", "kind": "job", "criticality": "high"},
            ],
        )
        self.assertIn("critical", data["criticalities"])

    def test_scopes_get_reads_one_scope_of_platform_toml(self):
        project = self.tmp_path / "p"
        project.mkdir()
        (project / "platform.toml").write_text(
            '[project]\nname = "x"\n\n[[scopes]]\nname = "prod"\nkind = "job"\ncriticality = "high"\n',
            encoding="utf-8",
        )

        result = asyncio.run(
            self.server.call_tool(
                "scopes_get", {"name": "prod", "project": str(project)}
            )
        )
        data = result.structured_content

        self.assertEqual(data, {"name": "prod", "kind": "job", "criticality": "high"})

    def test_scopes_get_refuses_a_scope_platform_toml_lacks(self):
        project = self.tmp_path / "p"
        project.mkdir()
        (project / "platform.toml").write_text(
            '[project]\nname = "x"\n', encoding="utf-8"
        )

        with self.assertRaises(Exception) as caught:
            asyncio.run(
                self.server.call_tool(
                    "scopes_get", {"name": "nope", "project": str(project)}
                )
            )

        self.assertIn("scopes_list", str(caught.exception))

    def test_readiness_answers_with_a_verdict_and_the_checks(self):
        from action_platform.core.context import Check
        from action_platform.core.facade import ActionPlatform

        project = self.tmp_path / "p"
        project.mkdir()
        (project / "platform.toml").write_text(
            '[project]\nname = "x"\n', encoding="utf-8"
        )
        checks = [
            Check("aws.credentials", True, "ok"),
            Check("aws.permissions", False, "may not deploy", fix="grant it"),
        ]

        with mock.patch.object(
            ActionPlatform, "check_readiness", return_value=checks
        ) as check:
            data = self.call(
                "deployments_readiness",
                project=str(project),
                scope="prod",
                version="1.2.3",
            )

        check.assert_called_once_with("prod", version="1.2.3", target=None)
        self.assertEqual(
            (data["stage"], data["verdict"], data["ok"]), ("prod", "blocked", False)
        )
        self.assertEqual(data["checks"][1]["fix"], "grant it")

        with mock.patch.object(
            ActionPlatform,
            "check_readiness",
            return_value=[Check("lockfile", False, "none", severity="warning")],
        ):
            data = self.call(
                "deployments_readiness", project=str(project), scope="prod"
            )

        self.assertEqual(data["verdict"], "ok")

    def test_gitflow_rules(self):
        rules = self.call("gitflow_rules")

        self.assertIn("feature", rules["kinds"])
        self.assertEqual(rules["protected"], ["develop", "main", "master"])
        self.assertIn("hotfix", rules["base"]["default branch (main/master)"])

    def test_install_platform_dry_run(self):
        install_templates(self.tmp_path)
        repo = self.tmp_path / "existing"
        repo.mkdir()
        git(repo, "init", "-q")
        (repo / "pyproject.toml").write_text(
            "[project]\nname = 'x'\n", encoding="utf-8"
        )

        data = self.call("install_platform", project=str(repo))

        self.assertTrue(data["dry_run"])
        self.assertIn("platform.toml", data["created"])
        self.assertFalse((repo / "platform.toml").exists())

    def init_project(self, **arguments):
        result = asyncio.run(self.server.call_tool("init_project", arguments))

        return result.structured_content.get("result", result.structured_content)

    def test_init_project_takes_the_user_s_owner_and_push_refuses_without_one(self):
        import tomllib

        from action_platform.core.scaffold import identity
        from action_platform.testing.fixtures import template_repo

        self.setenv(
            "ACTION_PLATFORM_TEMPLATES", str(template_repo(self.tmp_path / "t"))
        )
        out = self.tmp_path / "out"
        out.mkdir()

        with (
            mock.patch.object(identity, "account", return_value=""),
            mock.patch.object(identity, "git_author", return_value=""),
        ):
            data = self.init_project(
                type="web", stack="python", name="Demo", output=str(out)
            )

        self.assertEqual(
            (data["owner"], data["author"], data["license"]), ("", "", "none")
        )
        self.assertNotIn(
            "source_host",
            tomllib.loads((out / "demo/platform.toml").read_text(encoding="utf-8")),
        )

        with self.assertRaisesRegex(Exception, "has no owner"):
            asyncio.run(
                self.server.call_tool("push_project", {"project": str(out / "demo")})
            )

        with mock.patch.object(identity, "account", return_value="alice"):
            data = self.init_project(
                type="web", stack="python", name="Two", output=str(out), license="mit"
            )

        self.assertEqual(data["owner"], "alice")
        self.assertEqual(
            tomllib.loads((out / "two/platform.toml").read_text(encoding="utf-8"))[
                "source_host"
            ]["repo"],
            "alice/two",
        )

    def test_gitflow_audit_reports_problems(self):
        repo = self.tmp_path / "flow"
        repo.mkdir()
        git(repo, "init", "-q", "-b", "main")
        git(repo, "commit", "-q", "--allow-empty", "-m", "chore: bootstrap")
        git(repo, "tag", "v0.1.0")
        git(repo, "checkout", "-qb", "wip")
        git(repo, "commit", "-q", "--allow-empty", "-m", "did stuff")

        data = self.call("gitflow_audit", project=str(repo), since="v0.1.0")

        self.assertFalse(data["ok"])
        self.assertTrue(any("not git-flow" in p for p in data["problems"]))
        self.assertTrue(any("not a conventional commit" in p for p in data["problems"]))


@unittest.skipUnless(HAS_MCP, "mcp is not installed")
class EntryPointTest(TempCase):
    def test_main_bootstraps_as_mcp_before_building_the_server(self):
        calls = []
        server_ = mock.Mock()
        self.patch(server, "bootstrap", lambda component: calls.append(component))
        self.patch(
            server,
            "build",
            lambda remote, admin=False, profiles=None, toolsets=None: (
                calls.append(("build", remote)) or server_
            ),
        )

        server.main([])

        self.assertEqual(calls, ["mcp", ("build", None)])
        server_.run.assert_called_once_with()


class StartBranchToolTest(McpCase):
    def root(self):
        path = self.tmp_path / "r"
        path.mkdir()

        return path

    def test_passes_from_ref_and_worktree_through(self):
        repo = repo_with_origin(self.root())
        target = self.tmp_path / "wt"

        data = self.call(
            "start_branch",
            kind="feature",
            code="3",
            project=str(repo),
            push=False,
            from_ref="origin/main",
            worktree=str(target),
        )

        self.assertEqual(data["branch"], "feature/3")
        self.assertEqual(data["worktree"], str(target.resolve()))
        self.assertEqual(git(target, "rev-parse", "--abbrev-ref", "HEAD"), "feature/3")

    def test_push_branch_pushes_the_audited_branch(self):
        repo = repo_with_origin(self.root(), files={}, message="chore: bootstrap")
        git(repo, "checkout", "-qb", "bugfix/6-lockfile")
        git(repo, "commit", "-q", "--allow-empty", "-m", "fix(deps): relock")

        data = self.call("push_branch", project=str(repo))

        self.assertEqual(
            data,
            {
                "branch": "bugfix/6-lockfile",
                "created": True,
                "commits": ["fix(deps): relock"],
            },
        )
        self.assertIn("bugfix/6-lockfile", git(repo, "ls-remote", "--heads", "origin"))

    def test_worktree_true_creates_it_under_the_ignored_folder(self):
        repo = repo_with_origin(self.root())
        (repo / ".git" / "info" / "exclude").write_text(
            ".worktrees/\n", encoding="utf-8"
        )

        data = self.call(
            "start_branch",
            kind="feature",
            code="5",
            project=str(repo),
            push=False,
            worktree=True,
        )

        expected = (repo / ".worktrees" / "feature-5").resolve()
        self.assertEqual(data["worktree"], str(expected))
        self.assertEqual(
            git(expected, "rev-parse", "--abbrev-ref", "HEAD"), "feature/5"
        )

    def test_worktree_true_refuses_an_unignored_folder(self):
        repo = repo_with_origin(self.root())
        exclude = repo / ".git" / "info" / "exclude"
        exclude.write_text("!.worktrees/\n", encoding="utf-8")

        with self.assertRaises(Exception) as ctx:
            self.call(
                "start_branch",
                kind="feature",
                code="5",
                project=str(repo),
                push=False,
                worktree=True,
            )

        self.assertIn("not ignored", str(ctx.exception))

    def test_push_branch_accepts_the_worktree_as_project(self):
        repo = repo_with_origin(self.root(), files={}, message="chore: bootstrap")
        target = self.tmp_path / "wt"
        self.call(
            "start_branch",
            kind="bugfix",
            code="7",
            slug="lock",
            project=str(repo),
            push=False,
            worktree=str(target),
        )
        git(target, "commit", "-q", "--allow-empty", "-m", "fix(deps): relock")

        data = self.call("push_branch", project=str(target))

        self.assertEqual(data["branch"], "bugfix/7-lock")
        self.assertIn("bugfix/7-lock", git(repo, "ls-remote", "--heads", "origin"))

    def test_branches_worktrees_remove_removes_it_after_the_work(self):
        repo = repo_with_origin(self.root())
        target = self.tmp_path / "wt"
        self.call(
            "start_branch",
            kind="feature",
            code="8",
            project=str(repo),
            push=False,
            worktree=str(target),
        )

        data = self.call(
            "branches_worktrees_remove", worktree=str(target), project=str(repo)
        )

        self.assertEqual(data, {"path": str(target.resolve()), "branch": "feature/8"})
        self.assertFalse(target.exists())

    def test_worktree_is_null_without_one(self):
        repo = repo_with_origin(self.root())

        data = self.call(
            "start_branch", kind="feature", code="4", project=str(repo), push=False
        )

        self.assertIsNone(data["worktree"])

    def test_refuses_a_ref_that_is_not_the_base(self):
        repo = repo_with_origin(self.root())

        with self.assertRaises(Exception) as ctx:
            self.call(
                "start_branch",
                kind="feature",
                code="5",
                project=str(repo),
                push=False,
                from_ref="origin/elsewhere",
            )

        self.assertIn("origin/main", str(ctx.exception))


@unittest.skipUnless(HAS_MCP, "mcp is not installed")
class ArgumentErrorTest(unittest.TestCase):
    def setUp(self):
        from action_platform.mcp.server import PlatformMCP

        self.server = PlatformMCP("action-platform")

        @self.server.tool()
        def list_deployments(id: str, limit: int = 10) -> str:
            return id

    def problem(self, args: dict) -> str:
        from mcp.server.mcpserver.exceptions import ToolError

        with self.assertRaises(ToolError) as caught:
            asyncio.run(self.server.call_tool("list_deployments", args))

        return str(caught.exception)

    def test_a_missing_argument_is_one_line_naming_the_field(self):
        self.assertEqual(
            self.problem({}), "list_deployments: missing required argument: id"
        )

    def test_a_wrong_argument_names_the_field(self):
        text = self.problem({"id": "a1", "limit": "many"})

        self.assertTrue(text.startswith("list_deployments: invalid argument limit:"))
        self.assertNotIn("\n", text)
