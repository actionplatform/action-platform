from __future__ import annotations

import json
import subprocess
import tempfile
import unittest
from pathlib import Path

from action_platform.core.exception import ProviderError
from action_platform.core.vulnerabilities.engines import ABBREVIATED, NpmRegistry
from action_platform.core.vulnerabilities.remedy import (
    Remedy,
    Vulnerable,
    align_parents,
    bumps,
)

LOCKFILE = "package-lock.json"
MOCKER = "@vitest/mocker"


def lock(vitest: str, mocker: str, pin: str | None = None) -> str:
    return json.dumps(
        {
            "lockfileVersion": 3,
            "packages": {
                "": {"name": "sdk", "devDependencies": {"vitest": "^3.2.7"}},
                "node_modules/vitest": {
                    "version": vitest,
                    "dev": True,
                    "dependencies": {MOCKER: pin or mocker},
                },
                f"node_modules/{MOCKER}": {"version": mocker, "dev": True},
            },
        },
        indent=2,
    )


MANIFEST = json.dumps(
    {"name": "sdk", "devDependencies": {"vitest": "^3.2.7"}}, indent=2
)


class Releases:
    def __init__(self, known: dict[str, dict[str, dict[str, str]]] | None) -> None:
        self.known = known
        self.asked: list[str] = []

    def dependencies(self, name: str) -> dict[str, dict[str, str]] | None:
        self.asked.append(name)

        return None if self.known is None else self.known.get(name)


PINNED = Releases(
    {
        "vitest": {
            "3.2.7": {MOCKER: "3.2.7"},
            "4.1.10": {MOCKER: "4.1.10"},
            "4.1.11": {MOCKER: "4.1.11"},
            "4.1.12": {MOCKER: "4.1.12"},
            "4.2.0-beta.1": {MOCKER: "4.2.0-beta.1"},
        }
    }
)


def findings(vitest_fix: str | None = None) -> list[Vulnerable]:
    rows = [
        Vulnerable(
            LOCKFILE, "npm", MOCKER, "3.2.7", "4.1.11", False, "CVE-2026-112949"
        ),
        Vulnerable(LOCKFILE, "npm", MOCKER, "3.2.7", "4.1.12", False, "CVE-2026-84373"),
    ]

    if vitest_fix:
        rows.append(
            Vulnerable(LOCKFILE, "npm", "vitest", "3.2.7", vitest_fix, True, "CVE-V")
        )

    return rows


class AlignParentsTest(unittest.TestCase):
    def test_a_child_its_parent_pins_moves_with_the_lowest_parent_that_takes_the_fix(
        self,
    ):
        plan, covered = align_parents(
            LOCKFILE, lock("3.2.7", "3.2.7"), MANIFEST, bumps(findings()), PINNED
        )

        self.assertEqual([b.label for b in plan], ["vitest 3.2.7 → 4.1.12"])
        self.assertTrue(plan[0].direct)
        self.assertEqual(plan[0].vulns, ("CVE-2026-112949", "CVE-2026-84373"))
        self.assertEqual(
            [(c.bump.package, c.parent) for c in covered], [(MOCKER, "vitest")]
        )

    def test_findings_sharing_a_parent_merge_into_the_highest_target(self):
        plan, covered = align_parents(
            LOCKFILE,
            lock("3.2.7", "3.2.7"),
            MANIFEST,
            bumps(findings(vitest_fix="4.1.11")),
            PINNED,
        )

        self.assertEqual([b.label for b in plan], ["vitest 3.2.7 → 4.1.12"])
        self.assertEqual(plan[0].vulns, ("CVE-2026-112949", "CVE-2026-84373", "CVE-V"))
        self.assertEqual(len(covered), 1)

    def test_no_contradicting_versions_in_one_family(self):
        plan, _ = align_parents(
            LOCKFILE,
            lock("3.2.7", "3.2.7"),
            MANIFEST,
            bumps(findings(vitest_fix="4.1.11")),
            PINNED,
        )

        self.assertNotIn(MOCKER, {b.package for b in plan})

    def test_a_parent_range_that_takes_the_fix_changes_nothing(self):
        found = bumps(findings())
        loose = Releases({"vitest": {"3.2.7": {MOCKER: ">=3.2.7"}}})

        plan, covered = align_parents(
            LOCKFILE, lock("3.2.7", "3.2.7", ">=3.2.7"), MANIFEST, found, loose
        )

        self.assertEqual(plan, found)
        self.assertEqual(covered, [])

    def test_a_registry_that_cannot_say_changes_nothing(self):
        found = bumps(findings())

        plan, covered = align_parents(
            LOCKFILE, lock("3.2.7", "3.2.7"), MANIFEST, found, Releases(None)
        )

        self.assertEqual(plan, found)
        self.assertEqual(covered, [])

    def test_no_parent_release_takes_the_fix_so_the_child_is_overridden_under_it(self):
        stuck = Releases(
            {"vitest": {"3.2.7": {MOCKER: "3.2.7"}, "3.2.8": {MOCKER: "3.2.8"}}}
        )

        plan, covered = align_parents(
            LOCKFILE, lock("3.2.7", "3.2.7"), MANIFEST, bumps(findings()), stuck
        )

        self.assertEqual([b.package for b in plan], [MOCKER])
        self.assertEqual(plan[0].parents, ((("vitest", "3.2.7"),),))
        self.assertEqual(covered, [])


class NpmRegistryDependenciesTest(unittest.TestCase):
    def test_reads_every_release_from_the_abbreviated_metadata(self):
        calls = []

        def call(method, url, headers, body):
            calls.append((url, headers))

            return {
                "versions": {
                    "4.1.12": {
                        "dependencies": {MOCKER: "4.1.12"},
                        "peerDependencies": {"vite": "^6"},
                    },
                    "4.1.11": {},
                }
            }

        known = NpmRegistry(call=call).dependencies("vitest")

        self.assertEqual(
            known, {"4.1.12": {"vite": "^6", MOCKER: "4.1.12"}, "4.1.11": {}}
        )
        self.assertEqual(calls[0][0], "https://registry.npmjs.org/vitest")
        self.assertEqual(calls[0][1], {"accept": ABBREVIATED})

    def test_none_when_the_registry_cannot_say(self):
        def down(*args):
            raise ProviderError("down")

        self.assertIsNone(NpmRegistry(call=down).dependencies("vitest"))
        self.assertIsNone(NpmRegistry(call=lambda *a: []).dependencies("vitest"))


class Relock:
    def __init__(self, root: Path, lock: str, code: int = 0) -> None:
        self.root = root
        self.lock = lock
        self.code = code
        self.calls: list[list[str]] = []

    def __call__(self, args, cwd):
        self.calls.append(args)
        (cwd / LOCKFILE).write_text(self.lock, encoding="utf-8")

        return subprocess.CompletedProcess(args, self.code, "", "npm error ERESOLVE")


class RemedyParentsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        (self.root / "package.json").write_text(MANIFEST + "\n", encoding="utf-8")
        (self.root / LOCKFILE).write_text(lock("3.2.7", "3.2.7"), encoding="utf-8")

    def manifest(self) -> dict:
        return json.loads((self.root / "package.json").read_text(encoding="utf-8"))

    def test_only_the_parent_is_bumped_and_the_lockfile_resolves_the_fixed_child(self):
        run = Relock(self.root, lock("4.1.12", "4.1.12"))

        result = Remedy(self.root, run, PINNED).apply(bumps(findings("4.1.11")))

        self.assertEqual(self.manifest()["devDependencies"], {"vitest": "^4.1.12"})
        self.assertNotIn("overrides", self.manifest())
        self.assertEqual(len(run.calls), 1)
        self.assertEqual(
            sorted(b.label for b in result.fixed),
            ["@vitest/mocker 3.2.7 → 4.1.12", "vitest 3.2.7 → 4.1.12"],
        )
        self.assertEqual(result.left, [])

    def test_a_child_the_lockfile_still_holds_is_reported_with_the_reason(self):
        run = Relock(self.root, lock("4.1.12", "3.2.7"))

        result = Remedy(self.root, run, PINNED).apply(bumps(findings()))

        self.assertEqual([b.package for b in result.fixed], ["vitest"])
        self.assertEqual(
            [(x.bump.package, x.reason) for x in result.left],
            [(MOCKER, "npm kept a version below 4.1.12 after bumping vitest")],
        )

    def test_a_failed_install_leaves_the_covered_child_too(self):
        run = Relock(self.root, lock("3.2.7", "3.2.7"), code=1)

        result = Remedy(self.root, run, PINNED).apply(bumps(findings()))

        self.assertEqual(result.fixed, [])
        self.assertEqual(
            sorted(x.bump.package for x in result.left), [MOCKER, "vitest"]
        )
        self.assertEqual(self.manifest()["devDependencies"], {"vitest": "^3.2.7"})

    def test_no_parent_release_keys_the_child_override_by_the_parent(self):
        stuck = Releases({"vitest": {"3.2.7": {MOCKER: "3.2.7"}}})
        run = Relock(self.root, lock("3.2.7", "4.1.12", "4.1.12"))

        result = Remedy(self.root, run, stuck).apply(bumps(findings()))

        self.assertEqual(self.manifest()["overrides"], {"vitest": {MOCKER: "^4.1.12"}})
        self.assertEqual([b.package for b in result.fixed], [MOCKER])


if __name__ == "__main__":
    unittest.main()
