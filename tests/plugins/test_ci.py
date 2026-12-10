from __future__ import annotations

import json
import unittest
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

from typer.testing import CliRunner

from action_platform.abc.ci_runner import CIRunner, LogChunk, QueueItem
from action_platform.cli.commands import ci as ci_cmd
from action_platform.core.context import Cause, Change, Run
from action_platform.core.exception import ConfigError, ProviderError
from action_platform.core.security import destination
from action_platform.core.security.destination import NetworkPolicy
from action_platform.plugins import ci
from action_platform.plugins.options import FileOptions
from tests.mcp.support import HAS_MCP, McpCase

STARTED = datetime(2026, 11, 20, 12, 0, tzinfo=timezone.utc)


class Server(CIRunner):
    name = "acme_ci"

    def __init__(self, base_url, token=None, username=None):
        self.base_url, self.token, self.username = base_url, token, username
        self.chunks = [LogChunk("one\n", 4, True), LogChunk("two\n", 8, False)]

    def runs(self, job, limit=50):
        return [self.run(job, 7), self.run(job, 6)][:limit]

    def run(self, job, number):
        return Run(
            number=number,
            status="success",
            branch="main",
            started_at=STARTED,
            params={"REF": "v1.0.0", "GH": "ghp_" + "a" * 36},
            causes=[Cause("Started by user ana", "ana")],
            changes=[Change("abc1234", "ana", "feat: x")],
        )

    def log(self, job, number, start=0, node=None, limit=None):
        return next(c for c in self.chunks if c.next_start > start)

    def queue(self):
        return [QueueItem("team/app", STARTED, "Waiting for next available executor")]


def plugged():
    return mock.patch(
        "action_platform.core.module.load_ci_runners",
        return_value={"acme_ci": Server},
    )


ENV = {"AP_ACME_CI_URL": "https://ci.example.com", "AP_ACME_CI_TOKEN": "t0k"}


class Runner(unittest.TestCase):
    def setUp(self):
        patch = plugged()
        patch.start()
        self.addCleanup(patch.stop)
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def test_the_only_server_installed_is_the_default(self):
        with mock.patch.dict("os.environ", ENV):
            runner = ci.runner()

        self.assertIsInstance(runner, Server)
        self.assertEqual(
            (runner.base_url, runner.token), ("https://ci.example.com", "t0k")
        )

    def test_the_plugin_options_are_the_fallback(self):
        options = FileOptions("acme_ci", Path(self.tmp.name))
        options.set("url", "https://from-options")
        options.set("user", "ana")

        with mock.patch.dict("os.environ", {}, clear=True):
            runner = ci.runner("acme_ci", options)

        self.assertEqual(
            (runner.base_url, runner.username), ("https://from-options", "ana")
        )

    def test_without_a_url_the_setting_is_named(self):
        options = FileOptions("acme_ci", Path(self.tmp.name))

        with (
            mock.patch.dict("os.environ", {}, clear=True),
            self.assertRaisesRegex(ConfigError, "AP_ACME_CI_URL"),
        ):
            ci.runner("acme_ci", options)

    def test_the_platform_ignores_its_own_environment(self):
        options = FileOptions("acme_ci", Path(self.tmp.name))
        options.set("url", "https://from-organization")

        with (
            mock.patch.object(destination, "POLICY", [NetworkPolicy(enforce=True)]),
            mock.patch.dict("os.environ", ENV),
        ):
            runner = ci.runner("acme_ci", options)

        self.assertEqual(
            (runner.base_url, runner.token), ("https://from-organization", None)
        )

    def test_the_platform_never_falls_back_on_the_options_file(self):
        with (
            mock.patch.object(destination, "POLICY", [NetworkPolicy(enforce=True)]),
            mock.patch(
                "action_platform.plugins.environment.FileOptions"
            ) as file_options,
            self.assertRaisesRegex(ConfigError, "AP_ACME_CI_URL"),
        ):
            ci.runner("acme_ci")

        file_options.assert_not_called()

    def test_no_server_installed_says_so(self):
        with (
            mock.patch("action_platform.core.module.load_ci_runners", return_value={}),
            self.assertRaisesRegex(ConfigError, "none is installed"),
        ):
            ci.runner()


class Answers(unittest.TestCase):
    def setUp(self):
        self.ci = Server("https://ci")

    def test_a_run_carries_parameters_causes_and_changes(self):
        run = ci.run(self.ci, "team/app", 7)

        self.assertEqual(run["parameters"], {"REF": "v1.0.0", "GH": "****"})
        self.assertEqual(
            run["causes"], [{"description": "Started by user ana", "user": "ana"}]
        )
        self.assertEqual(run["changes"][0]["sha"], "abc1234")
        self.assertEqual(run["started_at"], STARTED.isoformat())

    def test_number_zero_is_the_latest(self):
        self.assertEqual(ci.run(self.ci, "team/app", 0)["number"], 7)

    def test_runs_log_and_queue(self):
        self.assertEqual([r["number"] for r in ci.runs(self.ci, "team/app", 1)], [7])
        self.assertEqual(
            ci.log(self.ci, "team/app", 7, 4),
            {"text": "two\n", "next_start": 8, "more": False},
        )
        self.assertEqual(ci.queue(self.ci)[0]["job"], "team/app")

    def test_the_log_is_masked(self):
        self.ci.chunks = [LogChunk("token ghp_" + "b" * 36 + "\n", 50, False)]

        self.assertEqual(ci.log(self.ci, "team/app", 7)["text"], "token ****\n")

    def test_annotations_are_stripped_from_the_log(self):
        self.ci.chunks = [LogChunk("\x1b[8mha:////4Abc=\x1b[0mok\n", 9, False)]

        self.assertEqual(ci.log(self.ci, "team/app", 7)["text"], "ok\n")

    def test_the_tail_reads_the_end_with_the_default_window(self):
        sizes = []
        self.ci.log_tail = lambda job, number, node=None, limit=None: (
            sizes.append(limit) or LogChunk("end\n", 99, False, 90, 99)
        )

        found = ci.log(self.ci, "team/app", 7, tail=True)

        self.assertEqual((found["text"], found["next_start"]), ("end\n", 99))
        self.assertEqual(sizes, [ci.LOG_DEFAULT])

    def test_what_the_ci_cannot_answer_is_a_provider_error(self):
        with self.assertRaisesRegex(ProviderError, "cannot list executors"):
            ci._ask(self.ci.executors)


class Commands(unittest.TestCase):
    def setUp(self):
        for patch in (plugged(), mock.patch.dict("os.environ", ENV)):
            patch.start()
            self.addCleanup(patch.stop)

    def test_run_prints_json(self):
        out = CliRunner().invoke(ci_cmd.app, ["run", "team/app", "7"])

        self.assertEqual(out.exit_code, 0, out.output)
        self.assertEqual(json.loads(out.output)["causes"][0]["user"], "ana")

    def test_log_follows_until_the_run_ends(self):
        with mock.patch.object(ci_cmd, "FOLLOW_SECONDS", 0):
            out = CliRunner().invoke(ci_cmd.app, ["log", "team/app", "7", "--follow"])

        self.assertEqual((out.exit_code, out.output), (0, "one\ntwo\n"))

    def test_queue(self):
        out = CliRunner().invoke(ci_cmd.app, ["queue"])

        self.assertEqual(
            json.loads(out.output)[0]["why"], "Waiting for next available executor"
        )


@unittest.skipUnless(HAS_MCP, "mcp is not installed")
class Tools(McpCase):
    def setUp(self):
        for patch in (plugged(), mock.patch.dict("os.environ", ENV)):
            patch.start()
            self.addCleanup(patch.stop)
        super().setUp()

    def test_the_tools_are_read_only(self):
        tools = self.tools()

        for name in ("ci_runs", "ci_run", "ci_log", "ci_queue"):
            self.assertTrue(tools[name].annotations.read_only_hint, name)

    def test_the_new_tools_take_no_kind_and_resolve_the_server_themselves(self):
        tools = self.tools()

        for name in (
            "pipelines_runs",
            "pipelines_get",
            "pipelines_logs",
            "pipelines_queue",
        ):
            with self.subTest(tool=name):
                self.assertNotIn("kind", tools[name].input_schema["properties"])
                self.assertTrue(tools[name].annotations.read_only_hint)
                self.assertFalse(tools[name].description.startswith("Deprecated:"))

        self.assertEqual(
            self.call("pipelines_get", pipeline="team/app", number=7)["status"],
            "success",
        )
        self.assertEqual(len(self.call("pipelines_runs", pipeline="team/app")), 2)
        self.assertTrue(
            self.call("pipelines_logs", pipeline="team/app", number=7)["more"]
        )
        self.assertEqual(self.call("pipelines_queue")[0]["job"], "team/app")

    def test_the_old_tools_keep_kind_and_say_they_moved(self):
        tools = self.tools()

        for old, new in (
            ("ci_runs", "pipelines_runs"),
            ("ci_run", "pipelines_get"),
            ("ci_log", "pipelines_logs"),
            ("ci_queue", "pipelines_queue"),
        ):
            with self.subTest(tool=old):
                self.assertIn("kind", tools[old].input_schema["properties"])
                self.assertTrue(
                    tools[old].description.startswith(
                        f"Deprecated: `{old}` is now `{new}`"
                    )
                )

        self.assertEqual(
            self.call("ci_run", job="team/app", number=7, kind="acme_ci")["number"], 7
        )

    def test_the_tools_answer_the_contract(self):
        self.assertEqual(
            self.call("ci_run", job="team/app", number=7)["status"], "success"
        )
        self.assertEqual(len(self.call("ci_runs", job="team/app")), 2)
        self.assertTrue(self.call("ci_log", job="team/app", number=7)["more"])
        self.assertEqual(self.call("ci_queue")[0]["job"], "team/app")


class Windowed(CIRunner):
    name = "windowed"

    def __init__(self, console: bytes, building: bool = False):
        self.console, self.building, self.reads = console, building, []

    def log(self, job, number, start=0, node=None, limit=None):
        window = self.console[start : start + (limit or 4)]
        self.reads.append(len(window))
        end = start + len(window)

        return LogChunk(window.decode(), end, self.building or end < len(self.console))


class Silent(CIRunner):
    name = "silent"


class Stream(unittest.TestCase):
    def test_the_stream_reads_window_by_window(self):
        runner = Windowed(b"x" * 10_000)

        chunks = list(runner.log_stream("job", 1, limit=1000))

        self.assertEqual(len(chunks), 10)
        self.assertEqual(max(runner.reads), 1000)
        self.assertEqual("".join(c.text for c in chunks), "x" * 10_000)

    def test_a_running_build_ends_where_it_stands(self):
        runner = Windowed(b"abcdef", building=True)

        self.assertEqual(
            "".join(c.text for c in runner.log_stream("job", 1, limit=4)), "abcdef"
        )

    def test_without_a_log_the_stream_is_not_implemented(self):
        with self.assertRaises(NotImplementedError):
            list(Silent().log_stream("job", 1))


class Sized(Windowed):
    name = "sized"

    def log_size(self, job, number, node=None):
        return len(self.console)


LINES = b"".join(b"line %04d\n" % i for i in range(1000))


class Tail(unittest.TestCase):
    def test_the_tail_reads_only_the_end_of_a_long_log(self):
        runner = Sized(LINES)

        chunk = runner.log_tail("job", 1, limit=1000)

        self.assertEqual(runner.reads, [1000])
        self.assertEqual(chunk.size, len(LINES))
        self.assertEqual(chunk.next_start, len(LINES))
        self.assertFalse(chunk.more)
        self.assertTrue(chunk.text.startswith("line "))
        self.assertTrue(LINES.endswith(chunk.text.encode()))
        self.assertEqual(chunk.start, len(LINES) - len(chunk.text.encode()))
        self.assertEqual(LINES[chunk.start - 1 : chunk.start], b"\n")

    def test_a_short_log_is_read_whole(self):
        runner = Sized(LINES[:50])

        chunk = runner.log_tail("job", 1, limit=1000)

        self.assertEqual((chunk.start, chunk.text), (0, LINES[:50].decode()))

    def test_a_running_build_follows_on_from_its_tail(self):
        chunk = Sized(LINES, building=True).log_tail("job", 1, limit=1000)

        self.assertTrue(chunk.more)
        self.assertEqual(chunk.next_start, len(LINES))

    def test_without_a_size_the_tail_is_the_first_window(self):
        runner = Windowed(LINES)

        chunk = runner.log_tail("job", 1, limit=1000)

        self.assertEqual(runner.reads, [1000])
        self.assertEqual((chunk.start, chunk.size), (0, None))
        self.assertTrue(chunk.more)

    def test_the_window_before_an_offset_ends_there_and_starts_on_a_line(self):
        runner = Sized(LINES)

        chunk = runner.log_before("job", 1, 5000, limit=1000)

        self.assertEqual(chunk.next_start, 5000)
        self.assertEqual(LINES[chunk.start : 5000], chunk.text.encode())
        self.assertTrue(chunk.text.startswith("line "))
        self.assertGreaterEqual(chunk.start, 4000)

    def test_the_window_before_a_line_inside_the_first_window_starts_at_zero(self):
        chunk = Sized(LINES).log_before("job", 1, 500, limit=1000)

        self.assertEqual((chunk.start, chunk.text), (0, LINES[:500].decode()))

    def test_nothing_comes_before_the_start(self):
        chunk = Sized(LINES).log_before("job", 1, 0, limit=1000)

        self.assertEqual((chunk.start, chunk.text, chunk.next_start), (0, "", 0))

    def test_without_a_log_the_tail_is_not_implemented(self):
        with self.assertRaises(NotImplementedError):
            Silent().log_tail("job", 1)
