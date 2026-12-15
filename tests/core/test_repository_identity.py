from __future__ import annotations

import unittest

from action_platform.core.repository_identity import (
    RepositoryIdentity,
    parse_repository,
    repository_key,
)


class RepositoryKeyTest(unittest.TestCase):
    def test_https_and_ssh_name_the_same_repository(self):
        self.assertEqual(
            repository_key("https://github.com/Acme/Orders.git"),
            repository_key("git@github.com:acme/orders"),
        )

    def test_every_form_gives_one_key(self):
        forms = [
            "acme/orders",
            "https://github.com/acme/orders",
            "https://github.com/acme/orders/",
            "https://github.com/acme/orders.git",
            "https://github.com/acme/orders.git/",
            "http://github.com/ACME/Orders",
            "https://user:token@github.com/acme/orders.git",
            "ssh://git@github.com/acme/orders.git",
            "ssh://git@github.com:22/acme/orders.git",
            "git@github.com:acme/orders.git",
            "github.com/acme/orders",
            "  https://github.com/acme/orders.git  ",
        ]

        for form in forms:
            with self.subTest(form=form):
                self.assertEqual(repository_key(form), "acme/orders")

    def test_a_url_without_owner_and_name_has_no_key(self):
        for form in ["", "   ", "orders", "https://github.com", "https://github.com/"]:
            with self.subTest(form=form):
                self.assertEqual(repository_key(form), "")

    def test_nested_groups_keep_the_whole_owner(self):
        self.assertEqual(
            repository_key("git@gitlab.com:Acme/Team/Orders.git"),
            "acme/team/orders",
        )


class ParseRepositoryTest(unittest.TestCase):
    def test_host_owner_and_name_are_normalized(self):
        self.assertEqual(
            parse_repository("git@GitHub.com:Acme/Orders.git"),
            RepositoryIdentity("github.com", "acme", "orders"),
        )

    def test_port_and_credentials_are_not_part_of_the_host(self):
        self.assertEqual(
            parse_repository("https://u:p@Git.Example.com:8443/acme/orders.git"),
            RepositoryIdentity("git.example.com", "acme", "orders"),
        )

    def test_a_slug_has_no_host(self):
        self.assertEqual(
            parse_repository("acme/orders"),
            RepositoryIdentity("", "acme", "orders"),
        )

    def test_a_name_ending_in_git_inside_keeps_its_text(self):
        self.assertEqual(parse_repository("acme/digit.github").name, "digit.github")

    def test_none_when_no_repository_is_named(self):
        self.assertIsNone(parse_repository("https://github.com/acme"))
