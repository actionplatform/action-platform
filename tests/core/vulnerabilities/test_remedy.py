from __future__ import annotations

import json
import subprocess
import tempfile
import unittest
from pathlib import Path

from action_platform.core.vulnerabilities.remedy import (
    Bump,
    Remedy,
    Vulnerable,
    bumps,
    failure_reason,
    lock_command,
    manager_of,
    pin_requirements,
    pnpm_workspace,
    raise_node,
    raise_pyproject,
    still_vulnerable,
)


def bump(package="lodash", target="4.17.21", lockfile="package-lock.json", **kw):
    return Bump(
        lockfile=lockfile,
        ecosystem=kw.pop("ecosystem", "npm"),
        package=package,
        versions=kw.pop("versions", ("4.17.15",)),
        target=target,
        direct=kw.pop("direct", True),
        vulns=kw.pop("vulns", ("CVE-1",)),
    )


def npm_lock(versions: dict[str, str]) -> str:
    packages = {"": {"name": "t", "dependencies": dict.fromkeys(versions, "*")}}
    packages |= {f"node_modules/{n}": {"version": v} for n, v in versions.items()}

    return json.dumps({"lockfileVersion": 3, "packages": packages})


class BumpSelectionTest(unittest.TestCase):
    def test_the_highest_fix_of_every_open_vulnerability_wins(self):
        found = bumps(
            [
                Vulnerable(
                    "package-lock.json", "npm", "axios", "1.6.0", "1.6.8", True, "CVE-B"
                ),
                Vulnerable(
                    "package-lock.json",
                    "npm",
                    "axios",
                    "1.6.0",
                    "1.12.0",
                    True,
                    "CVE-A",
                ),
                Vulnerable(
                    "package-lock.json",
                    "npm",
                    "axios",
                    "1.6.0",
                    "1.7.4",
                    False,
                    "CVE-C",
                ),
            ]
        )

        self.assertEqual(len(found), 1)
        self.assertEqual(found[0].target, "1.12.0")
        self.assertEqual(found[0].vulns, ("CVE-A", "CVE-B", "CVE-C"))
        self.assertTrue(found[0].direct)

    def test_one_bump_per_lockfile_and_package(self):
        found = bumps(
            [
                Vulnerable("a/package-lock.json", "npm", "axios", "1.6.0", "1.6.8"),
                Vulnerable("b/package-lock.json", "npm", "axios", "1.5.0", "1.6.8"),
                Vulnerable("b/package-lock.json", "npm", "axios", "1.4.0", "1.6.8"),
            ]
        )

        self.assertEqual(
            [b.lockfile for b in found], ["a/package-lock.json", "b/package-lock.json"]
        )
        self.assertEqual(found[1].versions, ("1.4.0", "1.5.0"))
        self.assertEqual(found[1].directory, "b")

    def test_no_fix_a_fixed_version_or_an_unknown_file_moves_nothing(self):
        self.assertEqual(
            bumps(
                [
                    Vulnerable("package-lock.json", "npm", "a", "1.0.0", None),
                    Vulnerable("package-lock.json", "npm", "b", "2.0.0", "1.9.0"),
                    Vulnerable("Cargo.toml", "crates.io", "c", "1.0.0", "1.0.1"),
                ]
            ),
            [],
        )

    def test_versions_order_by_value_not_text(self):
        found = bumps(
            [
                Vulnerable("poetry.lock", "PyPI", "django", "4.2.9", "4.2.10"),
                Vulnerable("poetry.lock", "PyPI", "django", "4.2.9", "4.2.16"),
            ]
        )

        self.assertEqual(found[0].target, "4.2.16")


class LockCommandTest(unittest.TestCase):
    def test_managers_by_file(self):
        self.assertEqual(
            [
                manager_of(f)
                for f in (
                    "package-lock.json",
                    "web/pnpm-lock.yaml",
                    "yarn.lock",
                    "poetry.lock",
                    "uv.lock",
                    "requirements-dev.txt",
                    "Cargo.lock",
                    "go.mod",
                    "composer.lock",
                    "Gemfile.lock",
                    "pom.xml",
                    "packages.lock.json",
                    "mix.lock",
                    "Package.resolved",
                    "Cargo.toml",
                )
            ],
            [
                "npm",
                "pnpm",
                "yarn",
                "poetry",
                "uv",
                "requirements",
                "cargo",
                "go",
                "composer",
                "bundler",
                "maven",
                "nuget",
                "mix",
                "swiftpm",
                None,
            ],
        )

    def test_node_managers_only_rewrite_the_lockfile_and_skip_scripts(self):
        npm = lock_command("npm", [bump()])
        pnpm = lock_command("pnpm", [bump()])
        classic = lock_command("yarn", [bump()], "# yarn lockfile v1\n")

        self.assertEqual(
            npm[:4], ["npm", "install", "--package-lock-only", "--ignore-scripts"]
        )
        self.assertEqual(
            pnpm, ["pnpm", "install", "--lockfile-only", "--ignore-scripts"]
        )
        self.assertIn("--ignore-scripts", classic)

    def test_yarn_berry_updates_the_lockfile_without_linking(self):
        self.assertEqual(
            lock_command("yarn", [bump()], "__metadata:\n  version: 8\n"),
            ["yarn", "install", "--mode=update-lockfile"],
        )

    def test_python_managers_name_the_packages_they_move(self):
        group = [
            bump("requests", "2.32.4", "poetry.lock"),
            bump("urllib3", "2.5.0", "poetry.lock"),
        ]

        self.assertEqual(
            lock_command("poetry", group),
            ["poetry", "update", "--lock", "--no-interaction", "requests", "urllib3"],
        )
        self.assertEqual(
            lock_command("uv", group),
            [
                "uv",
                "lock",
                "--upgrade-package",
                "requests",
                "--upgrade-package",
                "urllib3",
            ],
        )

    def test_requirements_are_edited_not_relocked(self):
        self.assertIsNone(lock_command("requirements", [bump()]))


class RaiseNodeTest(unittest.TestCase):
    def manifest(self, **tables):
        return json.dumps({"name": "t", **tables}, indent=2) + "\n"

    def test_direct_specs_keep_their_prefix(self):
        text, left = raise_node(
            self.manifest(
                dependencies={"a": "^1.0.0", "b": "~2.0.0", "c": "3.0.0"},
                devDependencies={"d": ">=1.0.0", "e": "1.x"},
            ),
            "npm",
            [
                bump("a", "1.2.0"),
                bump("b", "2.1.0"),
                bump("c", "3.0.1"),
                bump("d", "1.5.0"),
                bump("e", "1.9.0"),
            ],
        )
        data = json.loads(text)

        self.assertEqual(left, [])
        self.assertEqual(
            data["dependencies"], {"a": "^1.2.0", "b": "~2.1.0", "c": "3.0.1"}
        )
        self.assertEqual(data["devDependencies"], {"d": ">=1.5.0", "e": "^1.9.0"})
        self.assertNotIn("overrides", data)
        self.assertTrue(text.endswith("}\n"))

    def test_transitive_ones_land_in_the_override_table_of_each_manager(self):
        group = [bump("tough-cookie", "4.1.3", direct=False)]

        npm = json.loads(raise_node(self.manifest(), "npm", group)[0])
        pnpm = json.loads(raise_node(self.manifest(), "pnpm", group)[0])
        yarn = json.loads(raise_node(self.manifest(), "yarn", group)[0])

        self.assertEqual(npm["overrides"], {"tough-cookie": "^4.1.3"})
        self.assertEqual(pnpm["pnpm"]["overrides"], {"tough-cookie": "^4.1.3"})
        self.assertEqual(yarn["resolutions"], {"tough-cookie": "^4.1.3"})

    def test_forcing_a_direct_npm_dependency_references_its_own_spec(self):
        text, _ = raise_node(
            self.manifest(dependencies={"a": "^1.2.0"}),
            "npm",
            [bump("a", "1.2.0")],
            True,
        )

        self.assertEqual(json.loads(text)["overrides"], {"a": "$a"})

    def test_git_and_alias_specs_are_left(self):
        text, left = raise_node(
            self.manifest(dependencies={"a": "github:o/a", "b": "npm:c@1.0.0"}),
            "npm",
            [bump("a", "1.2.0"), bump("b", "1.2.0")],
        )

        self.assertEqual([x.bump.package for x in left], ["a", "b"])
        self.assertEqual(json.loads(text)["dependencies"]["a"], "github:o/a")

    def test_tabs_stay_tabs(self):
        text, _ = raise_node(
            '{\n\t"dependencies": {\n\t\t"a": "1.0.0"\n\t}\n}\n',
            "yarn",
            [bump("a", "1.0.1")],
        )

        self.assertIn('\n\t"dependencies"', text)


class RaisePyprojectTest(unittest.TestCase):
    def test_pep621_keeps_extras_markers_and_bounds_the_target_meets(self):
        text, raised = raise_pyproject(
            '[project]\ndependencies = [\n  "Requests[socks]>=2.20,<3,!=2.25.0 ; python_version >= \\"3.8\\"",\n'
            '  "urllib3<2",\n]\n\n[dependency-groups]\ndev = ["jinja2==3.1.2"]\n',
            [
                bump("requests", "2.32.4", "uv.lock"),
                bump("urllib3", "2.5.0", "uv.lock"),
                bump("jinja2", "3.1.6", "uv.lock"),
            ],
        )

        self.assertIn(
            '"Requests[socks]>=2.32.4,<3,!=2.25.0; python_version >= \\"3.8\\""', text
        )
        self.assertIn('"urllib3>=2.5.0"', text)
        self.assertIn('"jinja2>=3.1.6"', text)
        self.assertEqual(len(raised), 3)

    def test_poetry_tables_strings_and_inline_tables(self):
        text, raised = raise_pyproject(
            '[tool.poetry.dependencies]\npython = "^3.10"\nrequests = "~2.31.0"\n'
            'Django = { version = "^4.2", extras = ["argon2"] }\n\n'
            '[tool.poetry.group.dev.dependencies]\npytest = "7.4.0"\n\n'
            '[tool.other]\nrequests = "keep"\n',
            [
                bump("requests", "2.32.4", "poetry.lock"),
                bump("django", "4.2.16", "poetry.lock"),
                bump("pytest", "7.4.4", "poetry.lock"),
            ],
        )

        self.assertIn('requests = "~2.32.4"\n', text)
        self.assertIn('Django = { version = "^4.2.16", extras = ["argon2"] }', text)
        self.assertIn('pytest = "7.4.4"', text)
        self.assertIn('[tool.other]\nrequests = "keep"', text)
        self.assertIn('python = "^3.10"', text)
        self.assertEqual(len(raised), 3)

    def test_nothing_to_raise_leaves_the_file(self):
        source = '[project]\ndependencies = ["flask @ git+https://x/flask"]\n'

        self.assertEqual(
            raise_pyproject(source, [bump("flask", "3.0.0")]), (source, [])
        )


class PinRequirementsTest(unittest.TestCase):
    def test_pins_move_to_the_target(self):
        text, left = pin_requirements(
            "Django==4.2.9 ; python_version >= '3.8'\nrequests[socks]==2.31.0  # via x\nflask>=2\n",
            [
                bump("django", "4.2.16", "requirements.txt"),
                bump("requests", "2.32.4", "requirements.txt"),
            ],
        )

        self.assertEqual(
            text,
            "Django==4.2.16 ; python_version >= '3.8'\nrequests[socks]==2.32.4  # via x\nflask>=2\n",
        )
        self.assertEqual(left, [])

    def test_hashed_files_and_missing_pins_are_reported(self):
        hashed = "django==4.2.9 \\\n    --hash=sha256:abc\n"

        self.assertEqual(
            pin_requirements(hashed, [bump("django", "4.2.16")])[0], hashed
        )
        self.assertIn(
            "hashes", pin_requirements(hashed, [bump("django", "4.2.16")])[1][0].reason
        )
        self.assertEqual(
            len(pin_requirements("flask>=2\n", [bump("flask", "3.0.0")])[1]), 1
        )


class StillVulnerableTest(unittest.TestCase):
    def test_a_version_below_the_target_is_still_vulnerable(self):
        group = [
            bump("a", "1.2.0", versions=("1.1.0",)),
            bump("b", "2.0.1", versions=("2.0.0",)),
        ]
        lock = npm_lock({"a": "1.2.3", "b": "2.0.0"})

        self.assertEqual(
            [
                b.package
                for b in still_vulnerable("package-lock.json", lock, None, group)
            ],
            ["b"],
        )

    def test_an_older_line_below_the_vulnerable_versions_does_not_count(self):
        group = [bump("a", "4.17.21", versions=("4.17.15",))]

        self.assertEqual(
            still_vulnerable(
                "package-lock.json", npm_lock({"a": "3.10.1"}), None, group
            ),
            [],
        )


class Runner:
    def __init__(
        self,
        root: Path,
        lock: str | None = None,
        code: int = 0,
        error: Exception | None = None,
    ):
        self.root = root
        self.lock = lock
        self.code = code
        self.error = error
        self.calls: list[tuple[list[str], Path]] = []

    def __call__(self, args, cwd):
        self.calls.append((args, cwd))

        if self.error:
            raise self.error

        if self.lock is not None:
            (cwd / "package-lock.json").write_text(self.lock, encoding="utf-8")

        return subprocess.CompletedProcess(
            args, self.code, "", "npm ERR! ERESOLVE could not resolve"
        )


class RemedyTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "web").mkdir()
        self.manifest = (
            json.dumps({"name": "t", "dependencies": {"lodash": "^4.17.15"}}, indent=2)
            + "\n"
        )
        self.lock = npm_lock({"lodash": "4.17.15"})
        (self.root / "web/package.json").write_text(self.manifest, encoding="utf-8")
        (self.root / "web/package-lock.json").write_text(self.lock, encoding="utf-8")
        self.group = [bump(lockfile="web/package-lock.json")]

    def tearDown(self):
        self.tmp.cleanup()

    def test_relocked_in_the_lockfile_folder_and_checked(self):
        run = Runner(self.root, npm_lock({"lodash": "4.17.21"}))
        result = Remedy(self.root, run).apply(self.group)

        self.assertEqual([b.package for b in result.fixed], ["lodash"])
        self.assertEqual(result.left, [])
        self.assertEqual(
            sorted(result.changed), ["web/package-lock.json", "web/package.json"]
        )
        self.assertEqual(run.calls[0][1], self.root / "web")
        self.assertEqual(
            json.loads((self.root / "web/package.json").read_text(encoding="utf-8"))[
                "dependencies"
            ]["lodash"],
            "^4.17.21",
        )

    def test_a_version_the_manager_kept_gets_an_override_and_a_second_lock(self):
        run = Runner(self.root, npm_lock({"lodash": "4.17.15"}))
        result = Remedy(self.root, run).apply(self.group)

        self.assertEqual(len(run.calls), 2)
        self.assertEqual(
            json.loads((self.root / "web/package.json").read_text(encoding="utf-8"))[
                "overrides"
            ],
            {"lodash": "$lodash"},
        )
        self.assertIn("kept a version below", result.left[0].reason)

    def test_a_failed_lock_restores_every_file(self):
        result = Remedy(self.root, Runner(self.root, code=1)).apply(self.group)

        self.assertEqual(result.fixed, [])
        self.assertIn("ERESOLVE", result.left[0].reason)
        self.assertEqual(
            (self.root / "web/package.json").read_text(encoding="utf-8"), self.manifest
        )
        self.assertEqual(result.changed, [])

    def test_a_missing_tool_is_named(self):
        result = Remedy(
            self.root, Runner(self.root, error=FileNotFoundError("npm"))
        ).apply(self.group)

        self.assertIn("npm is not installed", result.left[0].reason)

    def test_the_new_ecosystems_are_reported_as_not_auto_fixable_yet(self):
        (self.root / "Cargo.lock").write_text("version = 3\n", encoding="utf-8")
        run = Runner(self.root)
        result = Remedy(self.root, run).apply(
            [bump("serde", "1.0.200", "Cargo.lock", ecosystem="crates.io")]
        )

        self.assertEqual(run.calls, [])
        self.assertEqual(result.fixed, [])
        self.assertEqual(result.changed, [])
        self.assertEqual(
            [x.reason for x in result.left],
            ["cargo lockfiles are not auto-fixable yet"],
        )

    def test_requirements_need_no_tool(self):
        (self.root / "requirements.txt").write_text("django==4.2.9\n", encoding="utf-8")
        run = Runner(self.root)
        result = Remedy(self.root, run).apply(
            [
                bump(
                    "django",
                    "4.2.16",
                    "requirements.txt",
                    ecosystem="PyPI",
                    versions=("4.2.9",),
                )
            ]
        )

        self.assertEqual(run.calls, [])
        self.assertEqual([b.package for b in result.fixed], ["django"])
        self.assertEqual(result.changed, ["requirements.txt"])

    def test_a_lockfile_gone_from_the_branch_is_reported(self):
        result = Remedy(self.root, Runner(self.root)).apply(
            [bump(lockfile="api/package-lock.json")]
        )

        self.assertIn("not in the repository", result.left[0].reason)

    def test_a_failed_second_lock_keeps_the_first_one(self):
        first = npm_lock({"lodash": "4.17.15", "other": "1.0.0"})
        calls = []

        def run(args, cwd):
            calls.append(args)

            if len(calls) == 1:
                (cwd / "package-lock.json").write_text(first, encoding="utf-8")

                return subprocess.CompletedProcess(args, 0, "", "")

            (cwd / "package-lock.json").write_text("broken", encoding="utf-8")

            return subprocess.CompletedProcess(
                args, 1, "", "npm ERR! override conflict"
            )

        result = Remedy(self.root, run).apply(self.group)

        self.assertEqual(len(calls), 2)
        self.assertEqual(
            (self.root / "web/package-lock.json").read_text(encoding="utf-8"), first
        )
        self.assertNotIn(
            "overrides",
            json.loads((self.root / "web/package.json").read_text(encoding="utf-8")),
        )
        self.assertIn("kept a version below", result.left[0].reason)

    def test_a_failed_install_reports_the_error_lines_not_the_log_pointer(self):
        clone = self.root.resolve()
        stderr = "\n".join(
            [
                "npm warn ERESOLVE overriding peer dependency",
                "npm error Cannot read properties of null (reading 'edgesOut')",
                f"npm error path {clone}/web/node_modules/vitest",
                "npm error A complete log of this run can be found in: /home/app/.npm/_logs/2026-11-29T05_00_00_000Z-debug-0.log",
            ]
        )

        def run(args, cwd):
            return subprocess.CompletedProcess(args, 1, "", stderr)

        result = Remedy(self.root, run).apply(self.group)
        reason = result.left[0].reason

        self.assertEqual(
            reason,
            "npm install failed: npm error Cannot read properties of null (reading 'edgesOut'); npm error path web/node_modules/vitest",
        )
        self.assertNotIn("/home/app", reason)
        self.assertNotIn(str(clone), reason)


class FailureReasonTest(unittest.TestCase):
    def test_error_lines_win_over_the_rest(self):
        lines = [
            "npm warn deprecated glob@7",
            "npm ERR! code ERESOLVE",
            "npm ERR! ERESOLVE unable to resolve dependency tree",
            "npm ERR! A complete log of this run can be found in:",
            "npm ERR!     /root/.npm/_logs/debug-0.log",
        ]

        self.assertEqual(
            failure_reason(lines, Path("/tmp/x")),
            "npm ERR! code ERESOLVE; npm ERR! ERESOLVE unable to resolve dependency tree",
        )

    def test_the_last_lines_when_none_is_marked_as_an_error(self):
        lines = [
            "Resolved 10 packages",
            "  × No solution found when resolving dependencies:",
            "  ╰─▶ Because django>=5 requires python>=3.10, we can conclude it is unusable.",
        ]

        self.assertEqual(
            failure_reason(lines, Path("/tmp/x")),
            "Resolved 10 packages; × No solution found when resolving dependencies:; ╰─▶ Because django>=5 requires python>=3.10, we can conclude it is unusable.",
        )

    def test_worker_paths_are_hidden_and_ranges_and_urls_kept(self):
        lines = [
            "ERR_PNPM_FETCH_404 GET https://registry.npmjs.org/@scope%2Fapp: Not Found",
            "error at /tmp/ap-security-fix-1/repo/web/package.json and ~/.cache/pnpm/x",
            "error wanted vitest@~4.1.12 from @vitest/mocker",
        ]

        self.assertEqual(
            failure_reason(lines, Path("/tmp/ap-security-fix-1/repo")),
            "ERR_PNPM_FETCH_404 GET https://registry.npmjs.org/@scope%2Fapp: Not Found; error at web/package.json and <path>; error wanted vitest@~4.1.12 from @vitest/mocker",
        )

    def test_a_long_answer_keeps_its_end(self):
        lines = [f"npm error line {i} " + "x" * 200 for i in range(30)]
        text = failure_reason(lines, Path("/tmp/x"))

        self.assertLessEqual(len(text), 1500)
        self.assertTrue(text.startswith("…"))
        self.assertTrue(text.endswith("line 29 " + "x" * 200))

    def test_nothing_said_answers_empty(self):
        lines = ["", "npm error A complete log of this run can be found in: x"]

        self.assertEqual(failure_reason(lines, Path("/tmp/x")), "")


class PnpmWorkspaceTest(unittest.TestCase):
    def test_overrides_are_added_next_to_the_other_keys(self):
        text = pnpm_workspace(
            "packages:\n  - apps/*\noverrides:\n  left-pad: 1.3.0\n  'tough-cookie': '^2.5.0'\nonlyBuiltDependencies: []\n",
            [bump("tough-cookie", "4.1.3"), bump("@scope/x", "2.0.1")],
        )

        self.assertEqual(
            text,
            "packages:\n  - apps/*\noverrides:\n  left-pad: 1.3.0\n  'tough-cookie': '^4.1.3'\n  '@scope/x': '^2.0.1'\nonlyBuiltDependencies: []\n",
        )

    def test_a_missing_file_gets_one(self):
        self.assertEqual(
            pnpm_workspace(None, [bump("tough-cookie", "4.1.3")]),
            "overrides:\n  'tough-cookie': '^4.1.3'\n",
        )


class CiVersionTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "package.json").write_text(
            json.dumps({"name": "t", "dependencies": {"lodash": "^4.17.15"}}),
            encoding="utf-8",
        )
        (self.root / "package-lock.json").write_text(
            npm_lock({"lodash": "4.17.15"}), encoding="utf-8"
        )

    def tearDown(self):
        self.tmp.cleanup()

    def workflow(self, text: str) -> None:
        (self.root / ".github/workflows").mkdir(parents=True)
        (self.root / ".github/workflows/ci.yml").write_text(text, encoding="utf-8")

    def test_lock_command_runs_the_version_ci_pins(self):
        self.assertEqual(
            lock_command("npm", [bump()], version="10.8.2")[:4],
            ["npx", "--yes", "npm@10.8.2", "install"],
        )
        self.assertEqual(
            lock_command("pnpm", [bump()], version="9.12.0")[:4],
            ["npx", "--yes", "pnpm@9.12.0", "install"],
        )

    def test_the_npm_the_lowest_ci_node_ships_relocks(self):
        self.workflow(
            "jobs:\n  t:\n    strategy:\n      matrix:\n        node: [18, 20]\n"
            "    steps:\n      - uses: actions/setup-node@v4\n        with:\n"
            "          node-version: ${{ matrix.node }}\n"
        )
        run = Runner(self.root, npm_lock({"lodash": "4.17.21"}))
        result = Remedy(self.root, run).apply([bump()])

        self.assertEqual(run.calls[0][0][:3], ["npx", "--yes", "npm@10"])
        self.assertEqual([b.package for b in result.fixed], ["lodash"])

    def test_package_manager_field_pins_npm(self):
        (self.root / "package.json").write_text(
            json.dumps(
                {
                    "name": "t",
                    "packageManager": "npm@10.8.2",
                    "dependencies": {"lodash": "^4.17.15"},
                }
            ),
            encoding="utf-8",
        )

        self.assertEqual(
            Remedy(self.root).ci_version("package-lock.json", "npm"), "10.8.2"
        )

    def test_nothing_pinned_keeps_the_installed_npm(self):
        run = Runner(self.root, npm_lock({"lodash": "4.17.21"}))
        Remedy(self.root, run).apply([bump()])

        self.assertEqual(run.calls[0][0][:2], ["npm", "install"])

    def test_a_failure_names_the_pinned_manager(self):
        self.workflow("jobs:\n  t:\n    steps:\n      - run: npm i -g npm@10.8.2\n")
        result = Remedy(self.root, Runner(self.root, code=1)).apply([bump()])

        self.assertTrue(result.left[0].reason.startswith("npm@10.8.2 install failed"))
