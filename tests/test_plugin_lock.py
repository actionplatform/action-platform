import importlib.util
import unittest
from pathlib import Path

SCRIPT = Path(__file__).parents[1] / ".github" / "scripts" / "plugin_lock.py"
spec = importlib.util.spec_from_file_location("plugin_lock", SCRIPT)
plugin_lock = importlib.util.module_from_spec(spec)
spec.loader.exec_module(plugin_lock)


class PluginLockTest(unittest.TestCase):
    def test_a_locked_plugin_older_than_the_index_is_reported(self):
        late = plugin_lock.behind(
            {"apx-alpha": "1.3.1", "apx-dokploy": "0.7.0", "apx-other": "1.0.0"},
            {"apx-alpha": "1.5.1", "apx-dokploy": "0.7.0"},
        )

        self.assertEqual(late, ["apx-alpha 1.3.1 is locked, the index has 1.5.1"])

    def test_versions_compare_as_numbers(self):
        self.assertEqual(
            plugin_lock.behind({"apx-a": "1.9.0"}, {"apx-a": "1.10.0"}),
            ["apx-a 1.9.0 is locked, the index has 1.10.0"],
        )
        self.assertEqual(
            plugin_lock.behind({"apx-a": "1.10.0"}, {"apx-a": "1.9.0"}), []
        )

    def test_a_package_with_many_plugins_counts_its_newest_record(self):
        found = plugin_lock.newest(
            [
                {"name": "aws-lambda", "pypi": "apx-aws", "latest": "1.0.0"},
                {"name": "aws-ssm", "pypi": "apx-aws", "latest": "1.1.0"},
                {"name": "aws-amplify", "pypi": "apx-aws", "latest": "1.0.1"},
                {"name": "local", "pypi": "", "latest": "9.0.0"},
            ]
        )

        self.assertEqual(found, {"apx-aws": "1.1.0"})
