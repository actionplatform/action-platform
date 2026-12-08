"""The platform's prompts and briefs name only the resource tools, never a deprecated alias."""

from __future__ import annotations

import re
import unittest
from pathlib import Path

from action_platform.core.operations import LEGACY_MCP

SERVICES = Path(__file__).resolve().parents[1] / "app" / "services"
LEGACY_NAMES = sorted(
    {
        old
        for olds in LEGACY_MCP.values()
        for old in olds
        if "_" in old or old == "whoami"
    },
    key=len,
    reverse=True,
)
LEGACY = re.compile(r"(?<![\w.])(" + "|".join(LEGACY_NAMES) + r")(?!\w)")


class LegacyToolNamesTest(unittest.TestCase):
    def test_no_prompt_names_a_deprecated_tool(self):
        files = sorted(SERVICES.rglob("*prompt*.py")) + sorted(
            (SERVICES / "briefs").glob("*.py")
        )

        self.assertTrue(files)

        for path in files:
            with self.subTest(file=path.name):
                self.assertEqual(LEGACY.findall(path.read_text()), [])
