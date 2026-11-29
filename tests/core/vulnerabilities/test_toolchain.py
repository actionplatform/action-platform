from __future__ import annotations

import json
import unittest

from action_platform.core.vulnerabilities.toolchain import Tool, Toolchain, detect

CI = """name: CI
on: [push]
jobs:
  test:
    runs-on: ubuntu-latest
    strategy:
      matrix:
        node: [18, 20, 22]
    steps:
      - uses: actions/checkout@v5
      - uses: actions/setup-node@v4
        with:
          node-version: ${{ matrix.node }}
          cache: npm
      - run: npm ci
      - run: npm test
"""
BLOCK_MATRIX = """jobs:
  test:
    strategy:
      matrix:
        node-version:
          - 18.x
          - 20.x
    steps:
      - name: Node
        uses: actions/setup-node@v4
        with:
          node-version: ${{ matrix.node-version }}
      - name: Pinned npm
        run: npm install -g npm@10.8.2
"""
WEB = """jobs:
  web:
    steps:
      - uses: actions/setup-node@v5
        with:
          node-version-file: apps/web/.nvmrc
      - uses: pnpm/action-setup@v4
        with:
          version: 9.12.0
"""
PYTHON = """jobs:
  test:
    steps:
      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"
      - run: pipx install poetry==1.8.3
      - uses: astral-sh/setup-uv@v5
        with:
          version: "0.5.1"
"""


def reader(files: dict[str, str]):
    return files.get


class WorkflowTest(unittest.TestCase):
    def test_matrix_node_versions_and_bundled_npm(self):
        chains = detect(reader({"ci.yml": CI}), ["ci.yml"])
        chain = chains[0]

        self.assertEqual(chain.tool("node"), Tool("node", ("18", "20", "22"), "ci.yml"))
        self.assertIsNone(chain.tool("npm"))
        self.assertEqual(
            chain.manager("npm"), Tool("npm", ("10",), "the npm Node 18 ships")
        )

    def test_block_matrix_and_a_pinned_npm(self):
        chain = detect(reader({"ci.yml": BLOCK_MATRIX}), ["ci.yml"])[0]

        self.assertEqual(chain.tool("node").versions, ("18.x", "20.x"))
        self.assertEqual(chain.manager("npm"), Tool("npm", ("10.8.2",), "ci.yml"))

    def test_node_version_file_and_pnpm_setup(self):
        files = {"web.yml": WEB, "apps/web/.nvmrc": "v20.11.1\n"}
        chain = detect(reader(files), ["web.yml"])[0]

        self.assertEqual(chain.tool("node").versions, ("20.11.1",))
        self.assertEqual(chain.manager("pnpm"), Tool("pnpm", ("9.12.0",), "web.yml"))

    def test_python_poetry_and_uv(self):
        chain = detect(reader({"py.yml": PYTHON}), ["py.yml"])[0]

        self.assertEqual(chain.tool("python").versions, ("3.12",))
        self.assertEqual(chain.manager("poetry").versions, ("1.8.3",))
        self.assertEqual(chain.manager("uv").versions, ("0.5.1",))

    def test_a_node_line_with_no_known_npm_says_nothing(self):
        chain = Toolchain(tools=(Tool("node", ("lts/*",), ".nvmrc"),))

        self.assertIsNone(chain.manager("npm"))


class RootFilesTest(unittest.TestCase):
    def test_package_manager_engines_and_nvmrc(self):
        files = {
            "package.json": json.dumps(
                {"packageManager": "npm@10.8.2+sha512.abc", "engines": {"node": ">=18"}}
            ),
            ".nvmrc": "20\n",
        }
        chain = detect(reader(files))[0]

        self.assertEqual(
            chain.manager("npm"),
            Tool("npm", ("10.8.2",), "package.json packageManager"),
        )
        self.assertEqual(chain.tool("node"), Tool("node", ("20",), ".nvmrc"))
        self.assertEqual(chain.engines, {"node": ">=18"})

    def test_ci_wins_over_the_repository_files(self):
        files = {"ci.yml": CI, ".nvmrc": "22\n"}

        self.assertEqual(
            detect(reader(files), ["ci.yml"])[0].tool("node").versions,
            ("18", "20", "22"),
        )

    def test_tool_versions_per_component_root(self):
        files = {
            "apps/web/.tool-versions": "nodejs 20.11.1\npython 3.12.1\n",
            "apps/web/package.json": json.dumps({"packageManager": "pnpm@9.1.0"}),
        }
        chains = {c.root: c for c in detect(reader(files), roots=["", "apps/web"])}

        self.assertEqual(set(chains), {"apps/web"})
        web = chains["apps/web"]
        self.assertEqual(web.tool("node").versions, ("20.11.1",))
        self.assertEqual(web.manager("pnpm").versions, ("9.1.0",))

    def test_round_trip(self):
        chain = detect(
            reader({"ci.yml": CI, "package.json": '{"engines": {"node": ">=18"}}'}),
            ["ci.yml"],
        )[0]

        self.assertEqual(Toolchain.from_dict(chain.as_dict()), chain)


if __name__ == "__main__":
    unittest.main()
