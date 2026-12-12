import importlib.util
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[2] / "deploy" / "plugin_requirements.py"
SPEC = importlib.util.spec_from_file_location("plugin_requirements", SCRIPT)
script = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = script
SPEC.loader.exec_module(script)

EXPORT = (
    "alembic==1.18.0 ; python_version >= '3.12' \\\n"
    "    --hash=sha256:aaa\n"
    "apx-aws-amplify==1.4.0 ; python_version >= '3.12' \\\n"
    "    --hash=sha256:bbb \\\n"
    "    --hash=sha256:ccc\n"
    "apx-dokploy==0.8.0 ; python_version >= '3.12' \\\n"
    "    --hash=sha256:ddd\n"
    "fastapi==0.115.0 ; python_version >= '3.12' \\\n"
    "    --hash=sha256:eee\n"
)


class PluginRequirementsTest(unittest.TestCase):
    def test_keeps_the_listed_plugins_with_their_hashes_and_every_other_package(self):
        kept = script.keep(EXPORT, script.wanted("apx-dokploy"))

        self.assertIn("apx-dokploy==0.8.0", kept)
        self.assertIn("--hash=sha256:ddd", kept)
        self.assertNotIn("apx-aws-amplify", kept)
        self.assertNotIn("--hash=sha256:bbb", kept)
        self.assertNotIn("--hash=sha256:ccc", kept)
        self.assertIn("alembic==1.18.0", kept)
        self.assertIn("fastapi==0.115.0", kept)

    def test_an_empty_list_drops_every_plugin(self):
        kept = script.keep(EXPORT, script.wanted(""))

        self.assertNotIn("apx-", kept)
        self.assertEqual(kept.count("--hash="), 2)

    def test_names_split_on_spaces_and_commas_and_ignore_case_and_underscores(self):
        self.assertEqual(
            script.wanted("Apx_Dokploy, apx-sentry  apx-jenkins"),
            {"apx-dokploy", "apx-sentry", "apx-jenkins"},
        )

    def test_writes_the_filtered_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            source, target = Path(tmp, "in.txt"), Path(tmp, "out.txt")
            source.write_text(EXPORT, encoding="utf-8")

            self.assertEqual(script.main("apx-sentry", str(source), str(target)), 0)
            self.assertNotIn("apx-", target.read_text(encoding="utf-8"))
