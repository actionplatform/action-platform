import unittest
from types import SimpleNamespace
from unittest import mock

from action_platform.core.exception import DeployError
from app.core.errors import Upstream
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
        def missing(version):
            raise DeployError("no release")

        service = self.service(self.deployer(missing))

        self.assertEqual(service.release_of("app", "9.9.9"), "9.9.9")

    def test_a_failed_checkout_is_not_hidden(self):
        def refused(id):
            raise Upstream("clone of demo failed: fatal: could not read Username")

        service = self.service(refused)

        with self.assertRaisesRegex(Upstream, "could not read Username"):
            service.release_of("app", "1.0.0")
