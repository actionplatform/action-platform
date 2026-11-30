import logging
import os
import stat
import subprocess
import sys
import unittest
from pathlib import Path

from action_platform.core.process import excerpt, resolve, stream
from action_platform.runtime.logging import attach, capture, emit, logger
from action_platform.testing.fixtures import TempCase


class LogSinkTest(TempCase):
    def test_records_and_emits_reach_the_sink_only_inside_capture(self):
        seen: list[str] = []

        emit("outside")
        logger.info("outside too")

        with capture(seen.append):
            emit("one\n")
            logger.info("two %s", 2)
            logger.debug("hidden")

        emit("after")

        self.assertEqual(seen, ["one", "two 2"])

    def test_another_logger_can_be_attached(self):
        seen: list[str] = []
        attach("apx_test")
        attach("apx_test")

        with capture(seen.append):
            logging.getLogger("apx_test").warning("careful")

        self.assertEqual(seen, ["careful"])

    def test_stream_emits_every_line_and_keeps_the_tail(self):
        seen: list[str] = []
        code = "import sys\nfor i in range(5): print('out', i)\nprint('err', file=sys.stderr)\nsys.exit(3)"

        with capture(seen.append):
            result = stream([sys.executable, "-u", "-c", code], tail=2)

        self.assertEqual(result.returncode, 3)
        self.assertFalse(result.ok)
        self.assertTrue(seen[0].startswith("$ "))
        self.assertEqual(seen[1:6], [f"out {i}" for i in range(5)])
        self.assertIn("err", seen)
        self.assertEqual(result.output.splitlines()[-1], "err")
        self.assertEqual(len(result.output.splitlines()), 2)


class ResolveTest(TempCase):
    def fake_tool(self) -> Path:
        folder = self.tmp_path
        if sys.platform == "win32":
            tool = folder / "faketool.cmd"
            tool.write_text("@echo off\r\necho fake %*\r\n", encoding="utf-8")
        else:
            tool = folder / "faketool"
            tool.write_text('#!/bin/sh\necho fake "$@"\n', encoding="utf-8")
            tool.chmod(tool.stat().st_mode | stat.S_IEXEC)

        return tool

    def on_path(self, folder: Path) -> None:
        self.setenv("PATH", f"{folder}{os.pathsep}{os.environ['PATH']}")

    def test_known_program_becomes_its_full_path(self):
        tool = self.fake_tool()

        self.on_path(tool.parent)
        args = resolve(["faketool", "a", "b"])

        self.assertEqual(Path(args[0]).resolve(), tool.resolve())
        self.assertEqual(args[1:], ["a", "b"])

    def test_unknown_program_keeps_its_name(self):
        self.assertEqual(resolve(["no-such-tool-xyz", "x"]), ["no-such-tool-xyz", "x"])
        self.assertEqual(resolve([]), [])

    def test_does_not_change_the_input(self):
        tool = self.fake_tool()
        args = ["faketool", "a"]

        self.on_path(tool.parent)
        resolve(args)

        self.assertEqual(args, ["faketool", "a"])

    def test_stream_runs_the_resolved_program(self):
        tool = self.fake_tool()

        self.on_path(tool.parent)
        result = stream(["faketool", "one"])

        self.assertTrue(result.ok)
        self.assertEqual(result.output.strip(), "fake one")

    def test_resolved_program_runs_without_a_shell(self):
        tool = self.fake_tool()

        self.on_path(tool.parent)
        done = subprocess.run(
            resolve(["faketool", "two"]),
            capture_output=True,
            encoding="utf-8",
        )

        self.assertEqual(done.stdout.strip(), "fake two")

    @unittest.skipUnless(
        sys.platform == "win32", "PATHEXT resolution of .cmd shims is Windows only"
    )
    def test_bare_name_finds_the_cmd_shim(self):
        tool = self.fake_tool()

        self.on_path(tool.parent)
        self.assertTrue(resolve(["faketool"])[0].lower().endswith(".cmd"))


class ExcerptTest(unittest.TestCase):
    def test_a_block_the_tool_repeats_is_kept_once(self):
        block = [
            "Running CustomMakeBuilder:MakeBuild",
            "Error: Make Failed: Ruby 3.3.12",
        ]

        self.assertEqual(
            excerpt(["$ make", *block, "", *block, *block]),
            "$ make\n" + "\n".join(block),
        )

    def test_the_cut_falls_on_a_line_and_keeps_the_end(self):
        lines = [f"line number {i:02d} of the output" for i in range(40)]
        out = excerpt(lines, limit=100)

        self.assertLessEqual(len(out), 100)
        self.assertTrue(out.endswith(lines[-1]))
        self.assertTrue(all(line in lines for line in out.splitlines()))

    def test_one_line_over_the_limit_is_cut_at_a_word(self):
        self.assertEqual(excerpt(["alpha beta gamma delta"], limit=14), "alpha beta…")

    def test_stream_failure_output_is_the_excerpt(self):
        code = "import sys\nfor _ in range(4): print('Error: boom')\nsys.exit(1)"
        result = stream([sys.executable, "-u", "-c", code])

        self.assertEqual(result.output, "Error: boom")
