from __future__ import annotations

import unittest
from unittest import mock

from app.core.shared.cache import TtlCache


class TtlCacheTest(unittest.TestCase):
    def test_an_entry_is_returned_until_it_expires(self):
        cache: TtlCache[int] = TtlCache(ttl=30.0, size=4)

        with mock.patch("app.core.shared.cache.time.monotonic", return_value=100.0):
            cache.put("a", 1)

        with mock.patch("app.core.shared.cache.time.monotonic", return_value=129.0):
            self.assertEqual(cache.get("a"), 1)

        with mock.patch("app.core.shared.cache.time.monotonic", return_value=130.0):
            self.assertIsNone(cache.get("a"))

        self.assertEqual(len(cache), 0)

    def test_the_least_recently_used_entry_leaves_first_past_the_size(self):
        cache: TtlCache[int] = TtlCache(ttl=30.0, size=2)
        cache.put("a", 1)
        cache.put("b", 2)
        cache.get("a")
        cache.put("c", 3)

        self.assertEqual(cache.get("a"), 1)
        self.assertIsNone(cache.get("b"))
        self.assertEqual(cache.get("c"), 3)
        self.assertEqual(len(cache), 2)

    def test_clear_empties_the_cache(self):
        cache: TtlCache[int] = TtlCache(ttl=30.0, size=2)
        cache.put("a", 1)
        cache.clear()

        self.assertIsNone(cache.get("a"))
