"""action_platform.providers.source — commits and tags made through the host's API, without a clone."""

from __future__ import annotations

import unittest
from unittest import mock

from action_platform.abc.source_host import WritesRepository
from action_platform.core.exception import BranchProtected, ProviderError
from action_platform.providers.source import rest
from action_platform.providers.source.bitbucket import SourceBitbucket
from action_platform.providers.source.github import SourceGithub
from action_platform.providers.source.gitlab import SourceGitlab


class GithubWritesTest(unittest.TestCase):
    def setUp(self):
        self.host = SourceGithub(repo="acme/x", token="ghp")
        self.calls: list[tuple] = []

    def answer(self, refused: str | None = None):
        def call(method, url, headers, body=None, ok=(200, 201, 204)):
            self.calls.append((method, url.split("/repos/acme/x")[1], body))

            if method == "GET":
                return {"tree": {"sha": "base-tree"}}

            if url.endswith("/git/trees"):
                return {"sha": "tree"}

            if url.endswith("/git/commits") or url.endswith("/git/tags"):
                return {"sha": "made"}

            if refused:
                raise ProviderError(refused)

            return {}

        return mock.patch.object(rest, "call", call)

    def test_a_commit_on_top_of_the_parent_moves_the_branch_without_force(self):
        with self.answer():
            sha = self.host.commit_files(
                "main", "parent", "chore(release): 1.0.0", {"LAST_VERSION": "1.0.0\n"}
            )

        self.assertEqual(sha, "made")
        self.assertEqual(self.calls[0][:2], ("GET", "/git/commits/parent"))
        self.assertEqual(self.calls[1][2]["base_tree"], "base-tree")
        self.assertEqual(self.calls[2][2]["parents"], ["parent"])
        self.assertEqual(
            self.calls[3],
            ("PATCH", "/git/refs/heads/main", {"sha": "made", "force": False}),
        )

    def test_a_new_branch_is_created_at_the_commit(self):
        with self.answer():
            self.host.commit_files("release/1.0.0", "p", "m", {"a": "b"}, create=True)

        self.assertEqual(
            self.calls[3],
            ("POST", "/git/refs", {"ref": "refs/heads/release/1.0.0", "sha": "made"}),
        )

    def test_a_protected_branch_is_named_as_such(self):
        with (
            self.answer(
                "PATCH x → 422: Protected branch update failed for refs/heads/main."
            ),
            self.assertRaises(BranchProtected),
        ):
            self.host.commit_files("main", "p", "m", {"a": "b"})

        with (
            self.answer("PATCH x → 422: Reference does not exist"),
            self.assertRaises(ProviderError) as other,
        ):
            self.host.commit_files("main", "p", "m", {"a": "b"})

        self.assertNotIsInstance(other.exception, BranchProtected)

    def test_an_annotated_tag_on_the_commit(self):
        with self.answer():
            self.host.tag_commit("v1.0.0", "made", "v1.0.0")

        self.assertEqual(
            self.calls,
            [
                (
                    "POST",
                    "/git/tags",
                    {
                        "tag": "v1.0.0",
                        "message": "v1.0.0",
                        "object": "made",
                        "type": "commit",
                    },
                ),
                ("POST", "/git/refs", {"ref": "refs/tags/v1.0.0", "sha": "made"}),
            ],
        )


class GitlabWritesTest(unittest.TestCase):
    def setUp(self):
        self.host = SourceGitlab(repo="g/x", token="glpat")

    def test_one_commit_with_an_action_per_file(self):
        with mock.patch.object(rest, "call", return_value={"id": "made"}) as call:
            sha = self.host.commit_files(
                "release/1.0.0",
                "parent",
                "m",
                {"LAST_VERSION": "1.0.0\n", "CHANGELOG.md": "# c"},
                added=frozenset({"CHANGELOG.md"}),
                create=True,
            )

        body = call.call_args[0][3]
        self.assertEqual(sha, "made")
        self.assertEqual(
            (body["branch"], body["start_sha"]), ("release/1.0.0", "parent")
        )
        self.assertEqual(
            [(a["action"], a["file_path"]) for a in body["actions"]],
            [("update", "LAST_VERSION"), ("create", "CHANGELOG.md")],
        )

    def test_a_refused_push_is_a_protected_branch(self):
        with (
            mock.patch.object(
                rest, "call", side_effect=ProviderError("POST x → 403: not allowed")
            ),
            self.assertRaises(BranchProtected),
        ):
            self.host.commit_files("main", "p", "m", {"a": "b"})

    def test_the_tag_names_the_commit(self):
        with mock.patch.object(rest, "call", return_value={}) as call:
            self.host.tag_commit("v1.0.0", "made", "v1.0.0")

        self.assertEqual(
            call.call_args[0][3],
            {"tag_name": "v1.0.0", "ref": "made", "message": "v1.0.0"},
        )


class CapabilityTest(unittest.TestCase):
    def test_bitbucket_does_not_write_through_its_api(self):
        self.assertIsInstance(SourceGithub(repo="a/b", token="t"), WritesRepository)
        self.assertIsInstance(SourceGitlab(repo="a/b", token="t"), WritesRepository)
        self.assertNotIsInstance(
            SourceBitbucket(repo="a/b", token="t", username="u"), WritesRepository
        )


if __name__ == "__main__":
    unittest.main()
