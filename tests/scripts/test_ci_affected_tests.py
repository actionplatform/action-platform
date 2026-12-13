import contextlib
import importlib.util
import io
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "ci" / "affected_tests.py"
spec = importlib.util.spec_from_file_location("ci_affected_tests", SCRIPT)
affected = importlib.util.module_from_spec(spec)
spec.loader.exec_module(affected)

FILES = {
    "pkg/__init__.py": "",
    "pkg/core.py": "VALUE = 1\n",
    "pkg/util.py": "from pkg import core\n",
    "pkg/rel.py": "from . import core\n",
    "pkg/lonely.py": "X = 1\n",
    "pkg/loader.py": "import importlib\n",
    "pkg/sub/__init__.py": "",
    "pkg/sub/leaf.py": "from ..util import core\n",
    "pkg/plugins/__init__.py": "",
    "pkg/plugins/hook.py": "Y = 1\n",
    "pkg/migrations/0001.py": "Z = 1\n",
    "tests/__init__.py": "",
    "tests/conftest.py": "",
    "tests/test_core.py": "import pkg.core\n",
    "tests/test_util.py": "from pkg.util import core\n",
    "tests/test_leaf.py": "from pkg.sub import leaf\n",
    "tests/test_rel.py": "import pkg.rel\n",
    "tests/test_a.py": "A = 1\n",
    "tests/test_b.py": "B = 1\n",
    "tests/test_c.py": "C = 1\n",
    "tests/test_d.py": "D = 1\n",
    "tests/test_e.py": "E = 1\n",
    "tests/test_f.py": "F = 1\n",
    "tests/test_g.py": "G = 1\n",
    "tests/test_h.py": "H = 1\n",
    "tests/test_i.py": "I = 1\n",
    "tests/test_j.py": "J = 1\n",
    "tests/test_k.py": "K = 1\n",
    "tests/test_l.py": "L = 1\n",
    "tests/test_m.py": "M = 1\n",
    "tests/test_n.py": "N = 1\n",
    "tests/test_o.py": "O = 1\n",
    "tests/test_loader.py": "import pkg.loader\n",
    "tests/test_hook.py": "import pkg.plugins.hook\n",
    "tests/test_lazy.py": "NAMES = {'x': 'pkg.lonely:X'}\n",
}


class SelectTest(unittest.TestCase):
    def setUp(self):
        holder = tempfile.TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        self.repo = Path(holder.name)

        for name, text in FILES.items():
            target = self.repo / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(text, encoding="utf-8")

    def select(self, *changed, root=".", package="pkg"):
        return affected.select(self.repo, root, package, list(changed))

    def test_transitive_importers_are_selected(self):
        self.assertEqual(
            self.select("pkg/core.py"),
            [
                "tests/test_core.py",
                "tests/test_leaf.py",
                "tests/test_rel.py",
                "tests/test_util.py",
            ],
        )

    def test_from_import_of_a_submodule_counts(self):
        self.assertEqual(self.select("pkg/sub/leaf.py"), ["tests/test_leaf.py"])

    def test_relative_imports_are_resolved(self):
        self.assertIn("tests/test_rel.py", self.select("pkg/rel.py"))

    def test_changed_test_file_selects_itself(self):
        self.assertEqual(self.select("tests/test_a.py"), ["tests/test_a.py"])

    def test_string_reference_to_a_module_counts(self):
        self.assertEqual(self.select("pkg/lonely.py"), ["tests/test_lazy.py"])

    def test_docs_markdown_and_web_are_ignored(self):
        self.assertEqual(self.select("README.md", "docs/a.rst", "apps/web/x.ts"), [])

    def test_other_non_python_file_means_all(self):
        self.assertIsNone(self.select("pyproject.toml"))
        self.assertIsNone(self.select("pkg/core.py", "poetry.lock"))

    def test_python_outside_the_suite_means_all(self):
        self.assertIsNone(self.select("scripts/other.py"))

    def test_deleted_python_file_means_all(self):
        self.assertIsNone(self.select("pkg/gone.py"))

    def test_conftest_means_all(self):
        self.assertIsNone(self.select("tests/conftest.py"))

    def test_migration_means_all(self):
        self.assertIsNone(self.select("pkg/migrations/0001.py"))

    def test_plugins_package_means_all(self):
        self.assertIsNone(self.select("pkg/plugins/hook.py"))

    def test_module_that_loads_by_name_means_all(self):
        self.assertIsNone(self.select("pkg/loader.py"))

    def test_module_reached_by_no_test_means_all(self):
        (self.repo / "pkg" / "orphan.py").write_text("Q = 1\n", encoding="utf-8")

        self.assertIsNone(self.select("pkg/orphan.py"))

    def test_more_than_half_of_the_suite_means_all(self):
        (self.repo / "pkg" / "wide.py").write_text("W = 1\n", encoding="utf-8")

        for name in range(40):
            (self.repo / "tests" / f"test_w{name}.py").write_text(
                "import pkg.wide\n", encoding="utf-8"
            )

        self.assertIsNone(self.select("pkg/wide.py"))

    def test_syntax_error_means_all(self):
        (self.repo / "pkg" / "broken.py").write_text("def (:\n", encoding="utf-8")

        self.assertIsNone(self.select("pkg/core.py"))

    def test_nested_root_prefixes_paths(self):
        nested = self.repo / "apps" / "api"

        for name in ("app/__init__.py", "app/svc.py", "tests/test_svc.py"):
            (nested / name).parent.mkdir(parents=True, exist_ok=True)

        (nested / "app/__init__.py").write_text("", encoding="utf-8")
        (nested / "app/svc.py").write_text("S = 1\n", encoding="utf-8")
        (nested / "tests/test_svc.py").write_text("import app.svc\n", encoding="utf-8")
        (nested / "tests/test_other.py").write_text("O = 1\n", encoding="utf-8")
        (nested / "tests/test_third.py").write_text("T = 1\n", encoding="utf-8")

        self.assertEqual(
            self.select("apps/api/app/svc.py", root="apps/api", package="app"),
            ["apps/api/tests/test_svc.py"],
        )

    def test_modules_package_init_means_all(self):
        init = self.repo / "pkg" / "modules" / "billing" / "__init__.py"
        init.parent.mkdir(parents=True)
        init.write_text("LAZY = {}\n", encoding="utf-8")

        self.assertIsNone(self.select("pkg/modules/billing/__init__.py"))


class MainTest(unittest.TestCase):
    def run_main(self, repo, *argv):
        out = io.StringIO()

        with contextlib.redirect_stdout(out):
            code = affected.main(["--repo", str(repo), "--package", "pkg", *argv])

        return code, out.getvalue().splitlines()

    def test_changed_files_print_one_test_per_line(self):
        with tempfile.TemporaryDirectory() as folder:
            repo = Path(folder)

            for name in ("pkg/__init__.py", "tests/__init__.py"):
                (repo / name).parent.mkdir(parents=True, exist_ok=True)
                (repo / name).write_text("", encoding="utf-8")

            (repo / "pkg" / "one.py").write_text("A = 1\n", encoding="utf-8")
            (repo / "tests" / "test_one.py").write_text(
                "import pkg.one\n", encoding="utf-8"
            )
            (repo / "tests" / "test_two.py").write_text("B = 1\n", encoding="utf-8")
            (repo / "tests" / "test_three.py").write_text("C = 1\n", encoding="utf-8")

            code, lines = self.run_main(repo, "--changed", "pkg/one.py")

        self.assertEqual((code, lines), (0, ["tests/test_one.py"]))

    def test_unprovable_diff_prints_all(self):
        with tempfile.TemporaryDirectory() as folder:
            Path(folder, "pkg").mkdir()
            Path(folder, "tests").mkdir()

            code, lines = self.run_main(Path(folder), "--changed", "poetry.lock")

        self.assertEqual((code, lines), (0, ["ALL"]))


if __name__ == "__main__":
    unittest.main()
