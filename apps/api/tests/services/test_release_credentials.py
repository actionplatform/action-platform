import unittest
from contextlib import contextmanager
from types import SimpleNamespace
from unittest import mock

from action_platform.core.flow.local import git
from app.schemas import ReleaseRequest
from app.schemas.common import SourceCredentials
from app.services.releases.service import ReleasesService


class ReleaseCredentialsTest(unittest.TestCase):
    def test_the_release_clone_runs_with_the_source_host_credentials(self):
        seen = {}

        @contextmanager
        def cloned(id, branch, credentials):
            seen["env"] = dict(git.AUTH_ENV.get() or {})
            context = SimpleNamespace(
                current_version="1.0.0",
                next_version="1.0.1",
                changelog="",
                branch="main",
                steps=[],
                pull_request="",
            )

            yield SimpleNamespace(release=lambda **_: context)

        registry = mock.Mock()
        registry.get.return_value = SimpleNamespace(url=None, name="app")
        service = ReleasesService(registry, configs=mock.Mock())
        body = ReleaseRequest(
            dry_run=False,
            credentials=SourceCredentials(kind="github", token="t0ken"),
        )

        with mock.patch.object(service, "_cloned", side_effect=cloned):
            result = service.release("app", body)

        self.assertEqual(seen["env"].get("AP_GIT_TOKEN"), "t0ken")
        self.assertEqual(result["next"], "1.0.1")
