import unittest
from unittest import mock

from app.core.errors import Gone, Upstream
from app.services.deployments import DeploymentsService


class ReleaseOfTest(unittest.TestCase):
    def setUp(self):
        self.service = DeploymentsService(mock.Mock(), configs=mock.Mock())
        patcher = mock.patch("app.services.deployments.service.ReleaseFiles")
        self.files = patcher.start().return_value
        self.addCleanup(patcher.stop)

    def test_the_release_head_sits_on(self):
        self.files.head_release.return_value = "v1.2.0"

        self.assertEqual(self.service.release_of("app", None), "1.2.0")

    def test_a_head_that_is_no_release_ships_nothing(self):
        self.files.head_release.return_value = None

        self.assertIsNone(self.service.release_of("app", None))

    def test_no_such_release_keeps_the_version_asked_for(self):
        self.files.at_tag.side_effect = Gone("no release 9.9.9")

        self.assertEqual(self.service.release_of("app", "9.9.9"), "9.9.9")

    def test_a_failed_read_of_the_remote_is_not_hidden(self):
        self.files.at_tag.side_effect = Upstream("fatal: could not read Username")

        with self.assertRaisesRegex(Upstream, "could not read Username"):
            self.service.release_of("app", "1.0.0")

    def test_a_failed_read_of_the_head_is_not_hidden(self):
        self.files.head_release.side_effect = Upstream("fatal: could not read Username")

        with self.assertRaisesRegex(Upstream, "could not read Username"):
            self.service.release_of("app", None)
