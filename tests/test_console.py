from __future__ import annotations

import io
import os
import subprocess
import sys
from pathlib import Path

from action_platform.runtime import console
from tests.support import TempCase

SYMBOLS = "✓ ✗ → ação"
ROOT = Path(__file__).resolve().parents[1]


def cp1252() -> io.TextIOWrapper:
    return io.TextIOWrapper(io.BytesIO(), encoding="cp1252")


class Utf8Test(TempCase):
    def streams(self) -> tuple[io.TextIOWrapper, io.TextIOWrapper]:
        out, err = cp1252(), cp1252()
        self.patch(sys, "stdout", out)
        self.patch(sys, "stderr", err)

        return out, err

    def test_windows_streams_become_utf8_with_replace(self):
        self.patch(sys, "platform", "win32")
        out, err = self.streams()

        console.utf8()

        for stream in (out, err):
            self.assertEqual(stream.encoding, "utf-8")
            self.assertEqual(stream.errors, "replace")
            stream.write(SYMBOLS)
            stream.flush()
            self.assertEqual(stream.buffer.getvalue().decode("utf-8"), SYMBOLS)

    def test_other_platforms_are_left_alone(self):
        self.patch(sys, "platform", "linux")
        out, _ = self.streams()

        console.utf8()

        self.assertEqual(out.encoding, "cp1252")

    def test_a_stream_without_reconfigure_is_skipped(self):
        self.patch(sys, "platform", "win32")
        self.patch(sys, "stdout", io.StringIO())
        self.patch(sys, "stderr", io.StringIO())

        console.utf8()

    def test_an_utf8_stream_is_not_touched(self):
        self.patch(sys, "platform", "win32")
        out = io.TextIOWrapper(io.BytesIO(), encoding="UTF8", errors="strict")
        self.patch(sys, "stdout", out)
        self.patch(sys, "stderr", cp1252())

        console.utf8()

        self.assertEqual(out.errors, "strict")


class ModuleEntryTest(TempCase):
    def run_module(self, *args: str) -> subprocess.CompletedProcess:
        env = {
            **os.environ,
            "PYTHONIOENCODING": "cp1252",
            "PYTHONPATH": os.pathsep.join(
                filter(None, [str(ROOT), os.environ.get("PYTHONPATH")])
            ),
        }

        return subprocess.run(
            [sys.executable, "-m", *args],
            capture_output=True,
            encoding="utf-8",
            errors="replace",
            env=env,
            cwd=self.tmp_path,
            timeout=120,
        )

    def test_python_m_action_platform_runs_the_cli(self):
        result = self.run_module("action_platform", "--help")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("init", result.stdout)

    def test_python_m_action_platform_mcp_runs_the_server(self):
        result = self.run_module("action_platform.mcp", "--help")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("--remote", result.stdout)
