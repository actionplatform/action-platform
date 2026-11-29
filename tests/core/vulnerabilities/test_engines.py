from __future__ import annotations

import unittest

from action_platform.core.exception import ProviderError
from action_platform.core.vulnerabilities.engines import (
    NpmRegistry,
    admits,
    dropped,
    floor,
)

TINYPOOL_2 = {
    "name": "tinypool",
    "version": "2.0.0",
    "engines": {"node": "^20.0.0 || >=22.0.0"},
}
MINIMATCH_11 = {
    "name": "minimatch",
    "version": "11.0.0",
    "engines": {"node": "20 || >=22"},
}
VITE_7 = {
    "name": "vite",
    "version": "7.0.0",
    "engines": {"node": "^20.19.0 || >=22.12.0"},
}
BRACE_1 = {"name": "brace-expansion", "version": "1.1.12"}


class Registry:
    def __init__(self, docs):
        self.docs = {(d["name"], d["version"]): d for d in docs}
        self.urls: list[str] = []

    def __call__(self, method, url, headers, body):
        self.urls.append(url)
        name, _, version = url.removeprefix("https://registry.npmjs.org/").rpartition(
            "/"
        )
        doc = self.docs.get((name, version))

        if doc is None:
            raise ProviderError("404")

        return doc


class RangeTest(unittest.TestCase):
    def test_admits(self):
        for spec, version, expected in (
            (">=18", (18, 0, 0), True),
            (">=20", (18, 20, 4), False),
            ("^20.0.0 || >=22.0.0", (21, 0, 0), False),
            ("^20.0.0 || >=22.0.0", (22, 1, 0), True),
            ("20 || >=22", (20, 5, 0), True),
            ("18.x", (18, 9, 0), True),
            ("~18.18", (18, 19, 0), False),
            ("^0.2.3", (0, 3, 0), False),
            ("1.2.3 - 2", (2, 9, 0), True),
            (">18", (18, 5, 0), False),
            (">18.1.0", (18, 1, 1), True),
            ("*", (4, 0, 0), True),
        ):
            self.assertEqual(admits(spec, version), expected, (spec, version))

    def test_not_a_range(self):
        self.assertIsNone(admits("lts/iron", (20, 0, 0)))

    def test_floor(self):
        self.assertEqual(floor(">=18"), (18, 0, 0))
        self.assertEqual(floor("^18.18.0 || >=20"), (18, 18, 0))
        self.assertEqual(floor("*"), (0, 0, 0))


class DroppedTest(unittest.TestCase):
    def test_node_20_fixes_drop_an_app_that_declares_18(self):
        for needs in (
            TINYPOOL_2["engines"]["node"],
            MINIMATCH_11["engines"]["node"],
            VITE_7["engines"]["node"],
        ):
            self.assertEqual(
                dropped(needs, ">=18", [(v, "ci.yml") for v in ("18", "20", "22")]),
                ["18.0.0 (engines `>=18`)", "18 (`ci.yml`)"],
                needs,
            )

    def test_a_fix_that_keeps_every_runtime_drops_nothing(self):
        self.assertEqual(
            dropped(">=18", ">=18", [("18", "ci.yml"), ("20", "ci.yml")]), []
        )

    def test_ci_lines_are_judged_by_their_newest_release(self):
        self.assertEqual(
            dropped("^18.18.0 || >=20", None, [("18.x", ".nvmrc"), ("16", "ci.yml")]),
            ["16 (`ci.yml`)"],
        )


class NpmRegistryTest(unittest.TestCase):
    def test_engines_of_one_version(self):
        call = Registry([TINYPOOL_2, BRACE_1])
        registry = NpmRegistry(call=call)

        self.assertEqual(
            registry.engines("tinypool", "2.0.0"), {"node": "^20.0.0 || >=22.0.0"}
        )
        self.assertEqual(registry.engines("brace-expansion", "1.1.12"), {})
        self.assertEqual(call.urls[0], "https://registry.npmjs.org/tinypool/2.0.0")

    def test_scoped_names_and_unknown_versions(self):
        call = Registry(
            [
                {
                    "name": "@vitest/runner",
                    "version": "2.0.0",
                    "engines": {"node": ">=18"},
                }
            ]
        )
        registry = NpmRegistry(call=call)

        self.assertEqual(registry.engines("@vitest/runner", "2.0.0"), {"node": ">=18"})
        self.assertEqual(
            call.urls[0], "https://registry.npmjs.org/@vitest/runner/2.0.0"
        )
        self.assertIsNone(registry.engines("tinypool", "9.9.9"))


if __name__ == "__main__":
    unittest.main()
