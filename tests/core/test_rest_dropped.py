from __future__ import annotations

import http.client
import unittest
from unittest import mock

from action_platform.core import rest
from action_platform.core.exception import ProviderError
from tests.core.test_rest_budget import Response

URL = "https://api.github.com/repos/acme/web/releases"


def dropped() -> http.client.RemoteDisconnected:
    return http.client.RemoteDisconnected(
        "Remote end closed connection without response"
    )


class DroppedConnectionTest(unittest.TestCase):
    def test_a_get_retries_once_when_the_peer_drops_the_connection(self):
        opened = mock.Mock(side_effect=[dropped(), Response([{"id": 1}])])

        with mock.patch.object(rest.destination, "urlopen", opened):
            self.assertEqual(rest.call("GET", URL, {}), [{"id": 1}])

        self.assertEqual(opened.call_count, 2)

    def test_a_get_dropped_twice_is_a_provider_error(self):
        opened = mock.Mock(side_effect=[dropped(), dropped()])

        with (
            mock.patch.object(rest.destination, "urlopen", opened),
            self.assertRaises(ProviderError),
        ):
            rest.call("GET", URL, {})

        self.assertEqual(opened.call_count, 2)

    def test_a_write_is_never_retried(self):
        opened = mock.Mock(side_effect=[dropped(), Response({})])

        with (
            mock.patch.object(rest.destination, "urlopen", opened),
            self.assertRaises(ProviderError),
        ):
            rest.call("POST", URL, {}, {"tag_name": "v1"})

        self.assertEqual(opened.call_count, 1)


if __name__ == "__main__":
    unittest.main()
