import unittest

from action_platform.core.security.redact import MASK, redact, strip_console_notes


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


class ConsoleNotesTest(unittest.TestCase):
    def test_an_escaped_annotation_goes(self):
        self.assertEqual(
            strip_console_notes("\x1b[8mha:////4AbC+/9=\x1b[0mstep ok\n"), "step ok\n"
        )

    def test_a_bare_annotation_goes_and_plain_text_stays(self):
        self.assertEqual(
            strip_console_notes("ha:////4AbC+/9=\nuses \x1b[32mgreen\x1b[0m\n"),
            "\nuses \x1b[32mgreen\x1b[0m\n",
        )
