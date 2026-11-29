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
            {"apx-aws-lambda": "1.3.1", "apx-dokploy": "0.7.0", "apx-other": "1.0.0"},
            {"apx-aws-lambda": "1.5.1", "apx-dokploy": "0.7.0"},
        )

        self.assertEqual(late, ["apx-aws-lambda 1.3.1 is locked, the index has 1.5.1"])

    def test_versions_compare_as_numbers(self):
        self.assertEqual(
            plugin_lock.behind({"apx-a": "1.9.0"}, {"apx-a": "1.10.0"}),
            ["apx-a 1.9.0 is locked, the index has 1.10.0"],
        )
        self.assertEqual(
            plugin_lock.behind({"apx-a": "1.10.0"}, {"apx-a": "1.9.0"}), []
        )
