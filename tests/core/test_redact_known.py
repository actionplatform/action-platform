import unittest

from action_platform.core.security.redact import MASK, redact


class RedactKnownTest(unittest.TestCase):
    def test_known_values_are_masked_verbatim(self):
        self.assertEqual(
            redact("key=not-a-shape-value end", ["not-a-shape-value"]),
            f"key={MASK} end",
        )

    def test_the_longest_value_goes_first_so_no_tail_is_left(self):
        self.assertEqual(
            redact("abcdefgh-longer", ["abcdefgh", "abcdefgh-longer"]), MASK
        )

    def test_an_empty_value_masks_nothing(self):
        self.assertEqual(redact("plain line", [""]), "plain line")

    def test_shapes_are_still_masked_without_known_values(self):
        self.assertEqual(redact("ghp_" + "A" * 36), MASK)
