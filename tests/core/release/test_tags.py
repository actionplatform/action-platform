"""Release tags: split, join and normalize."""

import unittest

from action_platform.core.release.tags import (
    join_tag,
    normalize_tag,
    parse_tag,
    split_tag,
)


class SplitTests(unittest.TestCase):
    def test_root_tag(self):
        self.assertEqual(split_tag("v1.2.3"), ("", "1.2.3"))

    def test_component_tag(self):
        self.assertEqual(split_tag("web/v1.2.3"), ("web", "1.2.3"))
        self.assertEqual(split_tag("apx-aws/v0.22.0-rc.1"), ("apx-aws", "0.22.0-rc.1"))

    def test_bare_version(self):
        self.assertEqual(split_tag("1.2.3"), ("", "1.2.3"))

    def test_surrounding_whitespace_is_ignored(self):
        self.assertEqual(split_tag(" web/v1.0.0 "), ("web", "1.0.0"))

    def test_other_tags_are_the_version(self):
        self.assertEqual(split_tag("latest"), ("", "latest"))
        self.assertIsNone(parse_tag("latest"))


class JoinTests(unittest.TestCase):
    def test_join_inverts_split(self):
        for tag in ("v1.2.3", "api/v0.22.0", "web/v1.0.0-rc.1"):
            self.assertEqual(join_tag(*split_tag(tag)), tag)


class NormalizeTests(unittest.TestCase):
    def test_bare_version_gets_the_prefix(self):
        self.assertEqual(normalize_tag("1.4.0"), "v1.4.0")

    def test_full_tags_are_kept(self):
        self.assertEqual(normalize_tag("v1.4.0"), "v1.4.0")
        self.assertEqual(normalize_tag(" web/v1.4.0"), "web/v1.4.0")

    def test_other_tags_are_kept(self):
        self.assertEqual(normalize_tag("latest"), "latest")
