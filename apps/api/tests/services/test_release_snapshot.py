import unittest
from unittest import mock

from app.services.jobs.handlers import JobHandlers


class ReleaseSnapshotTest(unittest.TestCase):
    def handlers(self) -> JobHandlers:
        found = JobHandlers.__new__(JobHandlers)
        found.registry = mock.Mock()
        found.configs = mock.Mock()

        return found

    def test_the_snapshot_after_a_release_comes_from_the_host(self):
        with (
            mock.patch("app.services.jobs.handlers.from_host", return_value={}),
            mock.patch("app.services.jobs.handlers.SnapshotService") as clone,
        ):
            self.handlers()._snapshot("r1", None)

        clone.assert_not_called()

    def test_a_host_that_cannot_answer_leaves_it_to_the_clone(self):
        with (
            mock.patch("app.services.jobs.handlers.from_host", return_value=None),
            mock.patch("app.services.jobs.handlers.SnapshotService") as clone,
        ):
            self.handlers()._snapshot("r1", None)

        clone.return_value.take.assert_called_once_with("r1")
