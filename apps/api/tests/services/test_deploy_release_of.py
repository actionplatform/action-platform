import unittest
from types import SimpleNamespace
from unittest import mock

from app.core.errors import Gone, Upstream
from app.services.deployments import DeploymentsService


class ReleaseOfTest(unittest.TestCase):
    def service(self, tool):
        service = DeploymentsService(mock.Mock(), configs=mock.Mock())
        patcher = mock.patch.object(service, "_tool", side_effect=tool)
        patcher.start()
        self.addCleanup(patcher.stop)

        return service

    def deployer(self, release_tag):
        return lambda id: SimpleNamespace(
            deployer=SimpleNamespace(release_tag=release_tag)
        )

    def test_the_release_head_sits_on(self):
        service = self.service(self.deployer(lambda v: ("v1.2.0", "1.2.0")))

        self.assertEqual(service.release_of("app", None), "1.2.0")

    def test_no_such_release_keeps_the_version_asked_for(self):
        service = self.service(self.deployer(lambda v: ("v1.2.0", "1.2.0")))

        with mock.patch("app.services.deployments.service.ReleaseFiles") as files:
            files.return_value.at_tag.side_effect = Gone("no release 9.9.9")

            self.assertEqual(service.release_of("app", "9.9.9"), "9.9.9")

    def test_a_failed_read_of_the_remote_is_not_hidden(self):
        service = self.service(self.deployer(lambda v: ("v1.2.0", "1.2.0")))

        with mock.patch("app.services.deployments.service.ReleaseFiles") as files:
            files.return_value.at_tag.side_effect = Upstream(
                "fatal: could not read Username"
            )

            with self.assertRaisesRegex(Upstream, "could not read Username"):
                service.release_of("app", "1.0.0")

    def test_a_failed_checkout_of_head_is_not_hidden(self):
        def refused(id):
            raise Upstream("clone of demo failed: fatal: could not read Username")

        service = self.service(refused)

        with self.assertRaisesRegex(Upstream, "could not read Username"):
            service.release_of("app", None)
