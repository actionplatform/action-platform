"""action_platform.core.naming — names fit their limit, deterministically, keeping their head."""

import hashlib
import unittest

from action_platform.core.naming import (
    PREFIX_MAX,
    aws_app_prefix,
    aws_prefix,
    fit,
)


class FitTest(unittest.TestCase):
    def test_a_name_below_the_limit_is_unchanged(self):
        self.assertEqual(fit("ap-acme", "-shop-orders", 64), "ap-acme-shop-orders")

    def test_a_name_exactly_at_the_limit_is_unchanged(self):
        tail = "-" + "x" * (64 - len("ap-acme") - 1)

        self.assertEqual(fit("ap-acme", tail, 64), "ap-acme" + tail)
        self.assertEqual(len(fit("ap-acme", tail, 64)), 64)

    def test_a_name_one_over_the_limit_is_cut_with_a_digest_of_the_full_name(
        self,
    ):
        tail = "-" + "x" * (65 - len("ap-acme") - 1)
        digest = hashlib.sha256(("ap-acme" + tail).encode()).hexdigest()[:6]

        name = fit("ap-acme", tail, 64)

        self.assertEqual(len(name), 64)
        self.assertTrue(name.startswith("ap-acme-x"))
        self.assertTrue(name.endswith(f"-{digest}"))

    def test_the_same_input_always_gives_the_same_name(self):
        tail = "-" + "y" * 100

        self.assertEqual(fit("ap-acme", tail, 64), fit("ap-acme", tail, 64))

    def test_two_long_names_sharing_their_start_stay_apart(self):
        start = "-" + "z" * 80

        self.assertNotEqual(
            fit("ap-acme", start + "-a", 64), fit("ap-acme", start + "-b", 64)
        )

    def test_a_cut_never_leaves_a_double_separator(self):
        name = fit("ap-acme", "-abc-" + "d" * 80, len("ap-acme-abc-") + 7)

        self.assertNotIn("--", name)
        self.assertTrue(name.startswith("ap-acme-abc-"))

    def test_a_head_that_leaves_no_room_for_the_digest_is_refused(self):
        with self.assertRaises(ValueError):
            fit("h" * 60, "-tail-that-overflows", 64)


class AwsAppPrefixTest(unittest.TestCase):
    def test_the_organization_and_the_app_are_kept_whole(self):
        self.assertEqual(
            aws_app_prefix("actionplatform-playground", "web-python-flask"),
            "ap-actionplatform-playground--web-python-flask-",
        )

    def test_no_app_prefix_starts_another_apps_names_or_names_made_before(self):
        web = aws_app_prefix("acme", "web") + "-"
        others = [
            aws_app_prefix("acme", "web-x") + "-prod",
            aws_app_prefix("acme", "shop-web") + "-prod",
            aws_prefix("acme", "web", "x") + "-prod",
            aws_prefix("acme", "shop", "web") + "-prod",
        ]

        for other in others:
            with self.subTest(other=other):
                self.assertFalse(other.startswith(web))

        self.assertFalse(
            (aws_app_prefix("acme", "shop-web") + "-prod").startswith(
                aws_prefix("acme", "shop", "web") + "-"
            )
        )


class AwsPrefixTest(unittest.TestCase):
    def test_a_short_app_keeps_its_plain_prefix(self):
        self.assertEqual(aws_prefix("acme", "shop", "orders"), "ap-acme-shop-orders")

    def test_a_prefix_exactly_at_the_maximum_is_unchanged(self):
        app = "a" * (PREFIX_MAX - len("ap-acme-shop-"))

        self.assertEqual(aws_prefix("acme", "shop", app), f"ap-acme-shop-{app}")

    def test_a_prefix_over_the_maximum_keeps_the_organization_part(self):
        app = "a" * (PREFIX_MAX - len("ap-acme-shop-") + 1)

        prefix = aws_prefix("acme", "shop", app)

        self.assertEqual(len(prefix), PREFIX_MAX)
        self.assertTrue(prefix.startswith("ap-acme-"))

    def test_the_reported_app_fits_and_keeps_its_organization(self):
        prefix = aws_prefix(
            "actionplatform-playground", "playground-web", "web-python-flask"
        )

        self.assertEqual(
            prefix, "ap-actionplatform-playground-playground-web-we-3b2cd3"
        )
        self.assertLessEqual(len(prefix), PREFIX_MAX)

    def test_the_longest_github_organization_still_fits(self):
        prefix = aws_prefix("o" * 39, "project", "app")

        self.assertTrue(prefix.startswith("ap-" + "o" * 39 + "-"))
        self.assertLessEqual(len(prefix), PREFIX_MAX)
