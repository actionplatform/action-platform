"""action_platform.remote.link — a checkout is linked when the CLI is logged in and its git remote is an app on that platform."""

from __future__ import annotations

from action_platform.core.exception import ActionPlatformError
from action_platform.remote import client
from action_platform.remote.client import RemoteError
from action_platform.remote.link import linked, repo_key
from tests.support import TempCase, git, repo_with_origin

APPS = [
    {"id": "r1", "name": "orders", "url": "https://github.com/acme/orders.git"},
]


class LinkedTest(TempCase):
    def setUp(self):
        super().setUp()
        self.repo = repo_with_origin(self.tmp_path)
        git(
            self.repo,
            "remote",
            "set-url",
            "origin",
            "git@github.com:acme/orders.git",
        )
        self.calls: list[str] = []
        self.answer: object = APPS
        self.known: object = {"known": False}

        def fake_request(method, url, body=None, token=None, **kwargs):
            self.calls.append(url)
            answer = self.known if "/repositories/known" in url else self.answer

            if isinstance(answer, Exception):
                raise answer

            return answer

        self.patch(client, "_request", fake_request)

    def login(self) -> None:
        self.setenv("AP_SERVER", "https://p.example")
        self.setenv("AP_TOKEN", "tok")

    def test_not_logged_in_is_not_linked_and_asks_nothing(self):
        self.assertIsNone(linked(self.repo))
        self.assertEqual(self.calls, [])

    def test_a_remote_that_is_an_app_there_is_linked(self):
        self.login()

        link = linked(self.repo)

        assert link is not None
        self.assertEqual(link.app.id, "r1")
        self.assertEqual(link.server, "https://p.example")
        self.assertEqual(link.branch, "main")

    def test_a_folder_inside_the_checkout_is_linked(self):
        self.login()
        nested = self.repo / "apps" / "api"
        nested.mkdir(parents=True)

        link = linked(nested)

        assert link is not None
        self.assertEqual(link.app.id, "r1")

    def test_a_remote_no_app_has_is_not_linked(self):
        self.login()
        self.answer = [{**APPS[0], "url": "https://github.com/acme/other.git"}]

        self.assertIsNone(linked(self.repo))

    def test_a_reachable_app_needs_no_second_question(self):
        self.login()

        linked(self.repo)

        self.assertFalse(any("/repositories/known" in url for url in self.calls))

    def test_an_app_the_token_does_not_reach_refuses(self):
        self.login()
        self.answer = []
        self.known = {"known": True}

        with self.assertRaisesRegex(
            ActionPlatformError,
            "acme/orders is an app in one of your organizations on https://p.example.*token.*nothing ran on this machine",
        ):
            linked(self.repo)

        self.assertIn(
            "https://p.example/api/v1/repositories/known?repository=acme%2Forders",
            self.calls,
        )

    def test_a_repository_no_organization_of_the_user_has_is_not_linked(self):
        self.login()
        self.answer = []

        self.assertIsNone(linked(self.repo))

    def test_a_platform_that_cannot_say_whether_the_repository_is_known_refuses(self):
        self.login()
        self.answer = []

        for failure in (
            None,
            {},
            {"known": "yes"},
            RemoteError(404, "Not Found"),
            RemoteError(503, "unavailable"),
            ActionPlatformError("cannot reach https://p.example: refused"),
        ):
            with self.subTest(failure=str(failure)):
                self.known = failure

                with self.assertRaisesRegex(
                    ActionPlatformError,
                    "https://p.example.*nothing ran on this machine",
                ):
                    linked(self.repo)

    def test_a_checkout_without_a_remote_is_not_linked(self):
        self.login()
        git(self.repo, "remote", "remove", "origin")

        self.assertIsNone(linked(self.repo))
        self.assertEqual(self.calls, [])

    def test_an_unreachable_platform_refuses(self):
        self.login()
        self.answer = ActionPlatformError("cannot reach https://p.example: refused")

        with self.assertRaisesRegex(ActionPlatformError, "https://p.example"):
            linked(self.repo)

    def test_a_failing_platform_refuses(self):
        self.login()
        self.answer = RemoteError(503, "unavailable")

        with self.assertRaisesRegex(ActionPlatformError, "https://p.example.*503"):
            linked(self.repo)


class RepoKeyTest(TempCase):
    def test_https_and_ssh_name_the_same_repository(self):
        self.assertEqual(
            repo_key("https://github.com/Acme/Orders.git"),
            repo_key("git@github.com:acme/orders"),
        )
