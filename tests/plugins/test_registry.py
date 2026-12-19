"""Plugins: found, switched on and off, tools prefixed and guarded, overlays merged, hooks called."""

import asyncio
import json
import unittest
from pathlib import Path
from unittest import mock

from action_platform.abc import Connection, ConnectionCheck, Plugin
from action_platform.core.flow import gitflow
from action_platform.core.scaffold.catalog import Matrix, with_plugin_clouds
from action_platform.core.wiring import wired
from action_platform.plugins import (
    Credential,
    FileOptions,
    Loaded,
    PluginError,
    Plugins,
    PluginState,
    registry,
)
from tests.mcp.support import HAS_MCP
from tests.support import TempCase


class Example(Plugin):
    slug = "example"
    description = "Says hello"
    needs = ["net: example.com"]

    def __init__(self) -> None:
        self.seen: list = []
        self.root: Path | None = None

    @property
    def overlays(self):
        return self.root

    def register(self, surface) -> None:
        surface.core.replace("gitflow_rules", StrictRules)

        if surface.mcp is None:
            return

        @surface.mcp.tool()
        def hello(name: str = "world") -> dict:
            return {"greeting": f"hello {name}"}

    def after_release(self, ctx) -> None:
        self.seen.append(("release", ctx))

    def after_deploy(self, results) -> None:
        raise RuntimeError("boom")


class StrictRules(gitflow.Rules):
    kinds = {"feature", "hotfix"}


class PluginsTest(TempCase):
    def setUp(self):
        super().setUp()
        self.state = PluginState(file=Path(self.tmp_path) / "plugins.json")
        self.example = Example()
        self.plugins = Plugins(
            [Loaded(self.example, "apx-example", "1.0.0")],
            self.state,
        )
        registry._current = self.plugins
        self.addCleanup(registry.reset)
        self.addCleanup(wired.restore, "gitflow_rules")

    def test_a_plugins_logger_reaches_the_job_sink(self):
        import logging

        from action_platform.runtime.logging import capture

        seen: list[str] = []
        loaded = Loaded(self.example, "apx-example", "1.0.0")

        self.assertEqual(loaded.module, "tests")

        with capture(seen.append):
            self.example.logger.info("pushing %s", "image")
            logging.getLogger("tests.plugins.deep").info("nested too")

        self.assertEqual(seen, ["pushing image", "nested too"])

    def test_discovery_attaches_every_plugin_found(self):
        import logging

        from action_platform.runtime.logging import capture

        ep = mock.Mock()
        ep.name = "example"
        ep.load.return_value = Example
        ep.dist = None
        seen: list[str] = []

        with mock.patch.object(registry, "entry_points", return_value=[ep]):
            found = registry.Plugins.find()

        with capture(seen.append):
            logging.getLogger("tests.anything").info("hello")

        self.assertEqual([f.slug for f in found], [self.example.slug])
        self.assertEqual(seen, ["hello"])

    def test_rows_and_flags_persist(self):
        self.assertEqual(self.plugins.rows()[0]["enabled"], True)

        self.plugins.disable("example")

        self.assertEqual(self.plugins.rows()[0]["enabled"], False)
        self.assertEqual(self.plugins.disabled_packages(), {"apx-example"})
        self.assertEqual(
            json.loads(self.state.file.read_text(encoding="utf-8"))["plugins"][
                "example"
            ]["enabled"],
            False,
        )
        self.assertEqual(PluginState.load(self.state.file).enabled("example"), False)

    def test_a_removed_plugin_cannot_be_enabled_and_is_forgotten_by_the_restart(self):
        self.state.mark_removed("example")

        with self.assertRaises(PluginError) as caught:
            self.plugins.enable("example")

        self.assertIn("removed", str(caught.exception))
        self.assertEqual(self.state.restart_pending(), ["example"])

        self.state.clear_restart()

        self.assertEqual(self.state.plugins, {})

    def test_discovery_forgets_a_removed_plugin_whose_package_is_gone(self):
        self.state.mark_removed("gone")

        with mock.patch.object(Plugins, "find", staticmethod(lambda known=None: [])):
            found = Plugins.discover(PluginState.load(self.state.file))

        self.assertEqual(found.state.plugins, {})
        self.assertEqual(PluginState.load(self.state.file).plugins, {})

    def test_unknown_slug_is_a_readable_error(self):
        with self.assertRaises(PluginError) as caught:
            self.plugins.enable("nope")

        self.assertIn("installed: example", str(caught.exception))

    @unittest.skipUnless(HAS_MCP, "mcp is not installed")
    def test_tools_come_out_prefixed_and_guarded(self):
        from action_platform.mcp import server

        mcp = server.build()
        names = {t.name for t in asyncio.run(mcp.list_tools())}

        self.assertIn("example_hello", names)

        result = asyncio.run(mcp.call_tool("example_hello", {"name": "you"}))

        self.assertEqual(json.loads(result.content[0].text)["greeting"], "hello you")

        self.plugins.disable("example")

        with self.assertRaises(Exception) as caught:
            asyncio.run(mcp.call_tool("example_hello", {}))

        self.assertIn("disabled", str(caught.exception))

    def test_plugin_overlay_replaces_the_repository_cloud(self):
        root = Path(self.tmp_path) / "overlays"
        (root / "cloud" / "fly").mkdir(parents=True)
        (root / "index.json").write_text(
            json.dumps(
                {"clouds": [{"id": "fly", "description": "Fly.io", "types": ["web"]}]}
            ),
            encoding="utf-8",
        )
        self.example.root = root
        matrix = Matrix.from_dict(
            {"clouds": [{"id": "fly", "description": "old"}, {"id": "docker"}]}
        )

        merged = with_plugin_clouds(matrix)
        fly = merged.cloud("fly")

        self.assertEqual({c.name for c in merged.clouds}, {"fly", "docker"})
        self.assertEqual(fly.description, "Fly.io")
        self.assertEqual(fly.source, "example")
        self.assertEqual(fly.root, root)

        self.plugins.disable("example")

        self.assertEqual(
            with_plugin_clouds(Matrix.from_dict({"clouds": []})).clouds, []
        )

    def test_a_plugin_replaces_a_slot_and_disabling_restores_it(self):
        self.plugins.register()

        self.assertIs(wired.gitflow_rules, StrictRules)
        self.assertIsNotNone(gitflow.check_branch("chore/1"))
        self.assertEqual(self.plugins.rows()[0]["replaces"], ["gitflow_rules"])

        self.plugins.disable("example")

        self.assertIs(wired.gitflow_rules, gitflow.Rules)
        self.assertIsNone(gitflow.check_branch("chore/1"))

        self.plugins.enable("example")

        self.assertIs(wired.gitflow_rules, StrictRules)

    def test_a_replacement_must_subclass_the_default(self):
        with self.assertRaises(Exception) as caught:
            wired.replace("releaser", StrictRules)

        self.assertIn("must subclass", str(caught.exception))

    def test_hooks_reach_enabled_plugins_and_failures_do_not_propagate(self):
        self.plugins.after_release("ctx")
        self.plugins.after_deploy([])

        self.assertEqual(self.example.seen, [("release", "ctx")])

        self.plugins.disable("example")
        self.plugins.after_release("again")

        self.assertEqual(len(self.example.seen), 1)


class ExcludedTemplateTest(TempCase):
    def test_an_overlay_is_refused_for_an_excluded_template(self):
        from action_platform.core.exception import TemplateError
        from action_platform.core.scaffold.catalog import Cloud
        from action_platform.core.scaffold.scaffolder import apply_cloud

        root = Path(self.tmp_path) / "overlays"
        (root / "cloud" / "plain").mkdir(parents=True)
        (root / "cloud" / "plain" / "DEPLOY.md").write_text("x\n", encoding="utf-8")
        project = Path(self.tmp_path) / "proj"
        project.mkdir()
        (project / "platform.toml").write_text(
            '[project]\nname = "proj"\ntype = "web"\nstack = "go"\n'
            'template = "grpc"\nlanguage = "go"\n',
            encoding="utf-8",
        )
        cloud = Cloud("plain", root=root, excludes={"web/go/grpc": "needs HTTP/2"})

        with self.assertRaises(TemplateError) as raised:
            apply_cloud(root, cloud, project)

        self.assertIn("needs HTTP/2", str(raised.exception))
        self.assertFalse((project / "DEPLOY.md").exists())


class RuntimeOverlayTest(TempCase):
    def test_the_overlay_renders_the_project_runtime(self):
        import json

        from action_platform.core.scaffold.catalog import Cloud
        from action_platform.core.scaffold.scaffolder import apply_cloud

        root = Path(self.tmp_path) / "overlays"
        overlay = root / "cloud" / "lambda"
        (overlay / "{{cookiecutter.project_slug}}").mkdir(parents=True)
        (overlay / "cookiecutter.json").write_text(
            json.dumps({"project_name": "x", "project_slug": "x", "runtime": ""}),
            encoding="utf-8",
        )
        (overlay / "{{cookiecutter.project_slug}}" / "template.yaml").write_text(
            "Runtime: {{ cookiecutter.runtime }}\n", encoding="utf-8"
        )
        project = Path(self.tmp_path) / "proj"
        project.mkdir()
        (project / "platform.toml").write_text(
            '[project]\nname = "proj"\ntype = "web"\nlanguage = "python"\n'
            'runtime = "python3.12"\n',
            encoding="utf-8",
        )

        apply_cloud(root, Cloud("lambda", root=root), project, record=False)

        self.assertEqual(
            (project / "template.yaml").read_text(encoding="utf-8"),
            "Runtime: python3.12\n",
        )


class UnsetCiOverlayTest(TempCase):
    def test_an_overlay_names_apps_configure_when_ci_is_none(self):
        import json

        from action_platform.core.exception import TemplateError
        from action_platform.core.scaffold.catalog import Cloud
        from action_platform.core.scaffold.scaffolder import apply_cloud

        root = Path(self.tmp_path) / "overlays"
        overlay = root / "cloud" / "lambda"
        (overlay / "{{cookiecutter.project_slug}}").mkdir(parents=True)
        (overlay / "cookiecutter.json").write_text(
            json.dumps(
                {
                    "project_name": "x",
                    "project_slug": "x",
                    "ci": ["github", "gitlab", "jenkins"],
                }
            ),
            encoding="utf-8",
        )
        (overlay / "{{cookiecutter.project_slug}}" / "file.txt").write_text(
            "x\n", encoding="utf-8"
        )
        project = Path(self.tmp_path) / "proj"
        project.mkdir()
        (project / "platform.toml").write_text(
            '[project]\nname = "proj"\ntype = "web"\nci = "none"\n',
            encoding="utf-8",
        )

        with self.assertRaises(TemplateError) as raised:
            apply_cloud(root, Cloud("lambda", root=root), project, record=False)

        message = str(raised.exception)
        self.assertIn("apps_configure", message)
        self.assertIn("github, gitlab, jenkins", message)
        self.assertFalse((project / "file.txt").exists())


class PlainOverlayTest(TempCase):
    def test_an_overlay_without_cookiecutter_is_copied_as_is(self):
        from action_platform.core.scaffold.catalog import Cloud
        from action_platform.core.scaffold.scaffolder import apply_cloud

        root = Path(self.tmp_path) / "overlays"
        (root / "cloud" / "plain" / "deploy").mkdir(parents=True)
        (root / "cloud" / "plain" / "DEPLOY.md").write_text(
            "# plain\n", encoding="utf-8"
        )
        (root / "cloud" / "plain" / "deploy" / "run.sh").write_text(
            "echo hi\n", encoding="utf-8"
        )
        project = Path(self.tmp_path) / "proj"
        project.mkdir()
        (project / "platform.toml").write_text(
            '[project]\nname = "proj"\ntype = "web"\nlanguage = "python"\n',
            encoding="utf-8",
        )

        apply_cloud(root, Cloud("plain", root=root), project)

        self.assertEqual(
            (project / "DEPLOY.md").read_text(encoding="utf-8"), "# plain\n"
        )
        self.assertTrue((project / "deploy" / "run.sh").exists())
        self.assertIn(
            'target = "plain"', (project / "platform.toml").read_text(encoding="utf-8")
        )

    def test_the_docker_overlay_records_the_image_and_its_workflow(self):
        import tomllib

        from action_platform.core.scaffold.catalog import Cloud
        from action_platform.core.scaffold.scaffolder import apply_cloud

        root = Path(self.tmp_path) / "overlays"
        (root / "cloud" / "docker").mkdir(parents=True)
        (root / "cloud" / "docker" / "Dockerfile").write_text(
            "FROM scratch\n", encoding="utf-8"
        )
        project = Path(self.tmp_path) / "proj"
        project.mkdir()
        (project / "platform.toml").write_text(
            '[project]\nname = "proj"\ntype = "web"\nci = "github"\nlanguage = "php"\n\n'
            '[source_host]\nkind = "github"\nrepo = "acme/proj"\n\n'
            '[deploy]\ntarget = "aws/lambda"\n',
            encoding="utf-8",
        )

        apply_cloud(root, Cloud("docker", root=root), project)

        deploy = tomllib.loads((project / "platform.toml").read_text(encoding="utf-8"))[
            "deploy"
        ]
        self.assertEqual(
            deploy["targets"],
            [
                {
                    "name": "docker",
                    "kind": "docker",
                    "run_by": "github_actions",
                    "image": "ghcr.io/acme/proj",
                    "workflow": "deploy.yml",
                    "overlay": True,
                }
            ],
        )

    def test_a_cloud_keeps_the_dockerfile_the_app_already_has(self):
        from action_platform.core.scaffold.catalog import Cloud
        from action_platform.core.scaffold.scaffolder import apply_cloud

        root = Path(self.tmp_path) / "overlays"
        (root / "cloud" / "docker").mkdir(parents=True)
        (root / "cloud" / "docker" / "Dockerfile").write_text(
            "FROM scratch\n", encoding="utf-8"
        )
        (root / "cloud" / "docker" / ".dockerignore").write_text(
            ".git\n", encoding="utf-8"
        )
        (root / "cloud" / "docker" / "DEPLOY.md").write_text(
            "# docker\n", encoding="utf-8"
        )
        project = Path(self.tmp_path) / "proj"
        project.mkdir()
        (project / "platform.toml").write_text(
            '[project]\nname = "proj"\ntype = "web"\nlanguage = "python"\n',
            encoding="utf-8",
        )
        (project / "Dockerfile").write_text("FROM python:3.12\n", encoding="utf-8")

        apply_cloud(root, Cloud("docker", root=root), project, record=False)

        self.assertEqual(
            (project / "Dockerfile").read_text(encoding="utf-8"), "FROM python:3.12\n"
        )
        self.assertEqual(
            (project / ".dockerignore").read_text(encoding="utf-8"), ".git\n"
        )
        self.assertEqual(
            (project / "DEPLOY.md").read_text(encoding="utf-8"), "# docker\n"
        )

    def test_a_dockerfile_cloud_takes_any_language_with_its_own_dockerfile(self):
        from action_platform.core.scaffold.catalog import Cloud
        from action_platform.core.scaffold.scaffolder import apply_cloud

        root = Path(self.tmp_path) / "overlays"
        (root / "cloud" / "docker").mkdir(parents=True)
        (root / "cloud" / "docker" / "Dockerfile").write_text(
            "FROM scratch\n", encoding="utf-8"
        )
        project = Path(self.tmp_path) / "proj"
        project.mkdir()
        (project / "platform.toml").write_text(
            '[project]\nname = "proj"\ntype = "web"\nlanguage = "rust"\n',
            encoding="utf-8",
        )
        (project / "Dockerfile").write_text("FROM rust:1\n", encoding="utf-8")
        cloud = Cloud("docker", languages=["python"], root=root, dockerfile=True)

        apply_cloud(root, cloud, project, record=False)

        self.assertEqual(
            (project / "Dockerfile").read_text(encoding="utf-8"), "FROM rust:1\n"
        )

    def test_a_dockerfile_cloud_names_the_way_out_for_another_language(self):
        from action_platform.core.exception import TemplateError
        from action_platform.core.scaffold.catalog import Cloud
        from action_platform.core.scaffold.scaffolder import apply_cloud

        root = Path(self.tmp_path) / "overlays"
        (root / "cloud" / "docker").mkdir(parents=True)
        project = Path(self.tmp_path) / "proj"
        project.mkdir()
        (project / "platform.toml").write_text(
            '[project]\nname = "proj"\ntype = "web"\nlanguage = "rust"\n',
            encoding="utf-8",
        )
        cloud = Cloud("docker", languages=["python"], root=root, dockerfile=True)

        with self.assertRaises(TemplateError) as raised:
            apply_cloud(root, cloud, project, record=False)

        self.assertIn("['python']", str(raised.exception))
        self.assertIn("add a Dockerfile", str(raised.exception))

    def test_a_cloud_without_dockerfile_builds_keeps_its_languages(self):
        from action_platform.core.exception import TemplateError
        from action_platform.core.scaffold.catalog import Cloud
        from action_platform.core.scaffold.scaffolder import apply_cloud

        root = Path(self.tmp_path) / "overlays"
        (root / "cloud" / "lambda").mkdir(parents=True)
        project = Path(self.tmp_path) / "proj"
        project.mkdir()
        (project / "platform.toml").write_text(
            '[project]\nname = "proj"\ntype = "web"\nlanguage = "rust"\n',
            encoding="utf-8",
        )
        (project / "Dockerfile").write_text("FROM rust:1\n", encoding="utf-8")

        with self.assertRaises(TemplateError):
            apply_cloud(root, Cloud("lambda", languages=["python"], root=root), project)

    def test_a_cloud_brings_its_dockerfile_when_the_app_has_none(self):
        from action_platform.core.scaffold.catalog import Cloud
        from action_platform.core.scaffold.scaffolder import apply_cloud

        root = Path(self.tmp_path) / "overlays"
        (root / "cloud" / "docker").mkdir(parents=True)
        (root / "cloud" / "docker" / "Dockerfile").write_text(
            "FROM scratch\n", encoding="utf-8"
        )
        project = Path(self.tmp_path) / "proj"
        project.mkdir()
        (project / "platform.toml").write_text(
            '[project]\nname = "proj"\ntype = "web"\nlanguage = "python"\n',
            encoding="utf-8",
        )

        apply_cloud(root, Cloud("docker", root=root), project, record=False)

        self.assertEqual(
            (project / "Dockerfile").read_text(encoding="utf-8"), "FROM scratch\n"
        )

    def test_an_overlay_can_leave_the_deploy_table_alone(self):
        from action_platform.core.scaffold.catalog import Cloud
        from action_platform.core.scaffold.scaffolder import apply_cloud

        root = Path(self.tmp_path) / "overlays"
        (root / "cloud" / "plain").mkdir(parents=True)
        (root / "cloud" / "plain" / "DEPLOY.md").write_text(
            "# plain\n", encoding="utf-8"
        )
        project = Path(self.tmp_path) / "proj"
        project.mkdir()
        manifest = '[project]\nname = "proj"\ntype = "web"\nlanguage = "python"\n'
        (project / "platform.toml").write_text(manifest, encoding="utf-8")

        apply_cloud(root, Cloud("plain", root=root), project, record=False)

        self.assertTrue((project / "DEPLOY.md").exists())
        self.assertEqual(
            (project / "platform.toml").read_text(encoding="utf-8"), manifest
        )


class OptionsTest(TempCase):
    def test_file_options_round_trip(self):
        from action_platform.plugins import FileOptions

        options = FileOptions("example", Path(self.tmp_path))

        self.assertIsNone(options.get("channel"))
        self.assertEqual(options.get("channel", "#dev"), "#dev")

        options.set("channel", "#ops")
        options.set("retries", 3)

        self.assertEqual(options.all(), {"channel": "#ops", "retries": 3})
        self.assertEqual(FileOptions("example", Path(self.tmp_path)).get("retries"), 3)

        options.delete("channel")
        options.delete("nope")

        self.assertEqual(options.all(), {"retries": 3})

    def test_the_surface_carries_the_plugin_options(self):
        from action_platform.plugins import FileOptions, Loaded, Plugins, PluginState

        seen = {}

        class Remembering(Plugin):
            slug = "mem"

            def register(self, surface) -> None:
                surface.options.set("hello", "world")
                seen["value"] = surface.options.get("hello")

        plugins = Plugins(
            [Loaded(Remembering(), "apx-mem", "1.0.0")],
            PluginState(file=Path(self.tmp_path) / "p.json"),
        )
        plugins.options_factory = lambda slug: FileOptions(slug, Path(self.tmp_path))
        plugins.register()

        self.assertEqual(seen, {"value": "world"})
        self.assertEqual(
            FileOptions("mem", Path(self.tmp_path)).all(), {"hello": "world"}
        )


class Reader(Plugin):
    slug = "reader"
    connections = [
        Connection("github", ("admin:org", "repo"), (("members", "write"),)),
    ]


class Lister(Plugin):
    slug = "lister"
    connections = [
        Connection("github", ("repo", "read:org"), (("members", "read"),)),
        Connection("sentry", ("org:read",)),
    ]


class ConnectionsTest(TempCase):
    def setUp(self):
        super().setUp()
        self.plugins = Plugins(
            [Loaded(Reader()), Loaded(Lister())],
            PluginState(file=Path(self.tmp_path) / "plugins.json"),
        )

    def test_scopes_are_the_union_of_the_enabled_plugins(self):
        self.assertEqual(
            self.plugins.connection_scopes("github"), ["admin:org", "repo", "read:org"]
        )
        self.assertEqual(self.plugins.connection_scopes("sentry"), ["org:read"])
        self.assertEqual(self.plugins.connection_scopes("gitlab"), [])

    def test_the_strongest_permission_wins(self):
        self.assertEqual(
            self.plugins.connection_permissions("github"), {"members": "write"}
        )

    def test_a_disabled_plugin_asks_for_nothing(self):
        self.plugins.state.set_enabled("reader", False)

        self.assertEqual(self.plugins.connection_scopes("github"), ["repo", "read:org"])
        self.assertFalse(self.plugins.declares("reader", "github"))

    def test_a_plugin_reads_only_what_it_declares(self):
        self.assertTrue(self.plugins.declares("lister", "sentry"))
        self.assertFalse(self.plugins.declares("reader", "sentry"))

    def test_rows_list_the_connections(self):
        row = next(r for r in self.plugins.rows() if r["slug"] == "reader")

        self.assertEqual(row["connections"][0]["permissions"], {"members": "write"})

    def test_options_hand_no_credential_on_a_machine(self):
        self.assertIsNone(FileOptions("reader").credential("github"))

    def test_a_credential_never_shows_its_token(self):
        self.assertNotIn("s3cret", repr(Credential("github", "s3cret", "me")))


class Checked(Plugin):
    slug = "checked"

    def __init__(self, answer=None, boom=False):
        self.answer = answer
        self.boom = boom
        self.seen = None

    def check_connection(self, options, identity=None):
        if self.boom:
            raise RuntimeError("down")

        self.seen = (options, identity)

        return self.answer


class ConnectionCheckTest(TempCase):
    def plugins(self, plugin):
        return Plugins(
            [Loaded(plugin, "apx-checked", "1.0.0")],
            PluginState(file=Path(self.tmp_path) / "p.json"),
        )

    def test_a_plugin_without_a_check_says_nothing(self):
        self.assertIsNone(
            self.plugins(Example()).check_connection("example", mock.Mock())
        )

    def test_the_answer_and_the_identity_reach_the_plugin_untouched(self):
        answer = ConnectionCheck("connected", "ok", {"version": "1"})
        plugin = Checked(answer)
        options, identity = mock.Mock(), mock.Mock()

        got = self.plugins(plugin).check_connection("checked", options, identity)

        self.assertIs(got, answer)
        self.assertTrue(got.ok)
        self.assertEqual(plugin.seen, (options, identity))

    def test_a_plugin_that_raises_answers_error(self):
        got = self.plugins(Checked(boom=True)).check_connection("checked", mock.Mock())

        self.assertEqual(got.status, "error")
        self.assertIn("down", got.detail)
        self.assertFalse(got.ok)

    def test_a_disabled_plugin_is_refused(self):
        plugins = self.plugins(Checked())
        plugins.disable("checked")

        with self.assertRaises(PluginError):
            plugins.check_connection("checked", mock.Mock())
