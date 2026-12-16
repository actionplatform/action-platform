from __future__ import annotations

import unittest

from app.services.workspace.facts import manifest_view, omitted

FILE = """[project]
name = "demo"

[deploy]
target = "docker"

[deploy.targets.prod]
target = "aws/lambda"

[[scopes]]
name = "prod"
"""

RENDERED = """[project]
name = "demo"

[deploy]
target = "docker"
"""


class ManifestViewTest(unittest.TestCase):
    def test_names_the_tables_the_rendering_leaves_out(self):
        view = manifest_view(RENDERED, FILE)

        self.assertEqual(view["file"], FILE)
        self.assertFalse(view["mirrored"])
        self.assertEqual(view["omitted"], ["deploy", "scopes"])

    def test_a_mirrored_file_omits_nothing(self):
        view = manifest_view(RENDERED, RENDERED)

        self.assertTrue(view["mirrored"])
        self.assertEqual(view["omitted"], [])

    def test_no_file_or_a_broken_one_omits_nothing(self):
        self.assertEqual(omitted(None, {}), [])
        self.assertEqual(omitted("[project", {}), [])
        self.assertFalse(manifest_view(RENDERED, None)["mirrored"])
