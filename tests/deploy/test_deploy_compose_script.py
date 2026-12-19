"""deploy/deploy-compose.sh — one deploy per target, in parallel, failing when any target fails."""

import os
import stat
import subprocess
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[2] / "deploy" / "deploy-compose.sh"


def run(*args, python=None):
    env = dict(os.environ)

    if python:
        env["PATH"] = f"{python}{os.pathsep}{env['PATH']}"

    return subprocess.run(
        ["sh", str(SCRIPT), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        env=env,
    )


class DeployComposeScriptTest(unittest.TestCase):
    def test_needs_both_versions_and_a_target(self):
        result = run("0.1.0", "0.2.0")

        self.assertEqual(result.returncode, 1)
        self.assertIn("usage:", result.stderr)

    def test_rejects_a_target_without_a_compose_id(self):
        result = run("0.1.0", "0.2.0", "host.example")

        self.assertEqual(result.returncode, 1)

    def test_runs_each_target_and_fails_when_one_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            stub = Path(tmp) / "python3"
            stub.write_text(
                '#!/bin/sh\necho "ran $*"\ncase "$*" in *bad*) exit 1;; esac\n',
                encoding="utf-8",
            )
            stub.chmod(stub.stat().st_mode | stat.S_IEXEC)

            ok = run("0.1.0", "0.2.0", "a.example,good", python=tmp)
            failed = run(
                "0.1.0", "0.2.0", "a.example,good", "b.example,bad,KEY_B", python=tmp
            )

        self.assertEqual(ok.returncode, 0)
        self.assertIn("--compose-id good", ok.stdout)
        self.assertEqual(failed.returncode, 1)
        self.assertIn("--key-env KEY_B", failed.stdout)


if __name__ == "__main__":
    unittest.main()
