import subprocess
import unittest
from contextlib import contextmanager
from types import SimpleNamespace
from unittest import mock

from action_platform.core.flow.local import git
from action_platform.core.release.hosted import Head
from app.core.errors import Conflict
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
                warnings=[],
            )

            yield SimpleNamespace(
                release=lambda **_: context,
                repo=SimpleNamespace(
                    run=lambda args: "",
                    attempt=lambda args: subprocess.CompletedProcess(args, 1, "", ""),
                    branch="main",
                ),
            )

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


class ReleasedCommitTest(unittest.TestCase):
    def service(self) -> ReleasesService:
        registry = mock.Mock()
        registry.get.return_value = SimpleNamespace(url=None, name="app")

        return ReleasesService(registry, configs=mock.Mock())

    def test_a_head_already_tagged_on_the_host_is_not_released_again(self):
        service = self.service()
        releaser = mock.Mock(
            head=Head("master", "abc", {"v0.32.1": "abc", "v0.32.0": "old"})
        )

        @contextmanager
        def hosted(id, branch, credentials):
            yield releaser

        with (
            mock.patch.object(service, "_hosted", side_effect=hosted),
            self.assertRaises(Conflict) as raised,
        ):
            service.release("app", ReleaseRequest(dry_run=False))

        self.assertTrue(
            str(raised.exception).startswith(
                "master is already released at this commit as v0.32.1: nothing new to release. Next: "
            )
        )
        releaser.release.assert_not_called()

    def test_a_cloned_head_already_tagged_is_not_released_again(self):
        service = self.service()
        platform = mock.Mock()
        platform.repo.run.return_value = "v0.32.1\n"
        platform.repo.branch = "main"

        @contextmanager
        def cloned(id, branch, credentials):
            yield platform

        with (
            mock.patch.object(service, "_cloned", side_effect=cloned),
            self.assertRaises(Conflict),
        ):
            service.release("app", ReleaseRequest(dry_run=True))

        platform.release.assert_not_called()
