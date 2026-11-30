import unittest

from action_platform.core.security.redact import without_credentials


class WithoutCredentialsTest(unittest.TestCase):
    def test_the_user_and_the_password_are_dropped(self):
        self.assertEqual(
            without_credentials(
                "https://x-access-token:s3cr3t@github.com/acme/web.git"
            ),
            "https://github.com/acme/web.git",
        )

    def test_a_port_is_kept(self):
        self.assertEqual(
            without_credentials("https://bot@git.acme.test:8443/acme/web.git"),
            "https://git.acme.test:8443/acme/web.git",
        )

    def test_a_url_without_credentials_is_unchanged(self):
        for url in (
            "https://github.com/acme/web.git",
            "git@github.com:acme/web.git",
            "",
        ):
            self.assertEqual(without_credentials(url), url)
