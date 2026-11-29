"""Path builders under Windows path semantics, exercised on any OS."""

from __future__ import annotations

import unittest
from pathlib import PurePath, PureWindowsPath
from unittest import mock

from action_platform.core import home
from action_platform.core.release.release import touched_files
from tests.support import TempCase


class WindowsUserFolder(PureWindowsPath):
    @classmethod
    def home(cls):
        return cls("C:\\Users\\ana")


class HomeOnWindowsTest(TempCase):
    def setUp(self):
        super().setUp()
        self.delenv("AP_PROFILE")

    def test_default_folder_is_under_the_user_folder(self):
        self.delenv("AP_HOME")
        self.delenv("XDG_CONFIG_HOME")

        with mock.patch.object(home, "Path", WindowsUserFolder):
            self.assertEqual(
                home.home(), PureWindowsPath("C:\\Users\\ana\\.action-platform")
            )

    def test_profile_folder_is_inside_the_home(self):
        self.delenv("AP_HOME")
        self.delenv("XDG_CONFIG_HOME")
        self.setenv("AP_PROFILE", "work")

        with mock.patch.object(home, "Path", WindowsUserFolder):
            self.assertEqual(
                home.home(),
                PureWindowsPath("C:\\Users\\ana\\.action-platform\\work"),
            )

    def test_ap_home_with_backslashes_is_the_base(self):
        self.setenv("AP_HOME", "D:\\cfg")

        with mock.patch.object(home, "Path", WindowsUserFolder):
            self.assertEqual(home.home(), PureWindowsPath("D:\\cfg\\action-platform"))


class TouchedFilesTest(unittest.TestCase):
    def test_git_gets_forward_slashes_from_a_windows_path(self):
        names = touched_files(
            PureWindowsPath("services\\api"), ("LAST_VERSION", "CHANGELOG.md")
        )

        self.assertEqual(
            names, ["services/api/LAST_VERSION", "services/api/CHANGELOG.md"]
        )

    def test_the_repository_root_adds_bare_names(self):
        self.assertEqual(
            touched_files(PureWindowsPath("."), ("LAST_VERSION",)), ["LAST_VERSION"]
        )

    def test_a_posix_path_is_unchanged(self):
        self.assertEqual(touched_files(PurePath("a/b"), ("x",)), ["a/b/x"])


if __name__ == "__main__":
    unittest.main()
