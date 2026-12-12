from __future__ import annotations

import unittest
import urllib.error
from unittest import mock

from action_platform.core import rest
from action_platform.core.exception import ProviderError
from tests.core.test_rest_budget import Response

URL = "https://api.github.com/repos/acme/web/compare/main...abc"


def unavailable(code: int = 502) -> urllib.error.HTTPError:
    return urllib.error.HTTPError(URL, code, "Bad Gateway", {}, None)


class UnavailableTest(unittest.TestCase):
    def setUp(self):
        sleep = mock.patch.object(rest.time, "sleep")
        self.sleep = sleep.start()
        self.addCleanup(sleep.stop)

    def test_a_get_answered_502_once_is_asked_again(self):
        opened = mock.Mock(side_effect=[unavailable(), Response({"ahead_by": 1})])

        with mock.patch.object(rest.destination, "urlopen", opened):
            self.assertEqual(rest.call("GET", URL, {}), {"ahead_by": 1})

        self.assertEqual(opened.call_count, 2)
        self.sleep.assert_called_once_with(rest.BACKOFF[0])

    def test_a_get_that_keeps_failing_gives_up_with_the_host_answer(self):
        opened = mock.Mock(side_effect=[unavailable(503)] * 3)

        with (
            mock.patch.object(rest.destination, "urlopen", opened),
            self.assertRaisesRegex(rest.Unavailable, "503"),
        ):
            rest.call("GET", URL, {})

        self.assertEqual(opened.call_count, 1 + len(rest.BACKOFF))

    def test_a_write_answered_502_is_never_asked_again(self):
        opened = mock.Mock(side_effect=[unavailable(), Response({})])

        with (
            mock.patch.object(rest.destination, "urlopen", opened),
            self.assertRaises(ProviderError),
        ):
            rest.call("POST", URL, {}, {"title": "x"})

        self.assertEqual(opened.call_count, 1)
        self.sleep.assert_not_called()

    def test_another_error_is_not_retried(self):
        opened = mock.Mock(side_effect=[unavailable(500)])

        with (
            mock.patch.object(rest.destination, "urlopen", opened),
            self.assertRaises(ProviderError),
        ):
            rest.call("GET", URL, {})

        self.assertEqual(opened.call_count, 1)


if __name__ == "__main__":
    unittest.main()
