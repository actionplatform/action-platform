"""action_platform.providers.source — commits, comparisons and files at a ref, read from each host instead of a clone."""

from __future__ import annotations

import base64
import io
import subprocess
import unittest
import urllib.error
from unittest import mock

from action_platform.core.context import CommitRow
from action_platform.core.exception import ProviderError
from action_platform.providers.source import rest
from action_platform.providers.source.bitbucket import SourceBitbucket
from action_platform.providers.source.github import SourceGithub
from action_platform.providers.source.gitlab import SourceGitlab

TOML = '[project]\nname = "x"\n'


def encoded(text: str) -> str:
    return base64.b64encode(text.encode()).decode()


class GithubReadsTest(unittest.TestCase):
    def setUp(self):
        self.host = SourceGithub(repo="acme/x", token="ghp")

    def commit(self, sha, message):
        return {
            "sha": sha,
            "commit": {
                "message": message,
                "author": {"name": "Ada", "date": "2026-11-27T10:00:00Z"},
            },
        }

    def test_commits_newest_first_with_the_subject_only(self):
        with mock.patch.object(
            rest,
            "call",
            return_value=[
                self.commit("b", "feat: b\n\nbody"),
                self.commit("a", "fix: a"),
            ],
        ) as call:
            rows = self.host.commits("acme/x", "feature/7-x", 2)

        self.assertIn(
            "/repos/acme/x/commits?sha=feature%2F7-x&per_page=2", call.call_args[0][1]
        )
        self.assertEqual([r.subject for r in rows], ["feat: b", "fix: a"])
        self.assertIsInstance(rows[0], CommitRow)
        self.assertEqual((rows[0].author, rows[0].date.hour), ("Ada", 10))

    def test_compare_reverses_github_s_oldest_first(self):
        with mock.patch.object(
            rest,
            "call",
            return_value={
                "commits": [self.commit("a", "old"), self.commit("b", "new")]
            },
        ) as call:
            rows = self.host.compare("acme/x", "v1.0.0", "master")

        self.assertIn("/compare/v1.0.0...master", call.call_args[0][1])
        self.assertEqual([r.sha for r in rows], ["b", "a"])

    def test_file_decodes_and_a_missing_one_is_none(self):
        with mock.patch.object(
            rest, "call", return_value={"type": "file", "content": encoded(TOML)}
        ):
            self.assertEqual(self.host.file("acme/x", "master", "platform.toml"), TOML)

        with mock.patch.object(rest, "call", side_effect=rest.Missing("404")):
            self.assertIsNone(self.host.file("acme/x", "master", "platform.toml"))

        with mock.patch.object(rest, "call", return_value=[{"type": "file"}]):
            self.assertIsNone(self.host.file("acme/x", "master", "apps"))


class GitlabReadsTest(unittest.TestCase):
    def setUp(self):
        self.host = SourceGitlab(repo="acme/x", token="glpat")

    def commit(self, sha, title):
        return {
            "id": sha,
            "title": title,
            "author_name": "Ada",
            "authored_date": "2026-11-27T10:00:00Z",
        }

    def test_commits_compare_and_file(self):
        with mock.patch.object(
            rest, "call", return_value=[self.commit("b", "feat: b")]
        ) as call:
            rows = self.host.commits("acme/x", "master", 1)

        self.assertIn(
            "/projects/acme%2Fx/repository/commits?ref_name=master&per_page=1",
            call.call_args[0][1],
        )
        self.assertEqual(
            (rows[0].sha, rows[0].subject, rows[0].author), ("b", "feat: b", "Ada")
        )

        with mock.patch.object(
            rest,
            "call",
            return_value={
                "commits": [self.commit("a", "old"), self.commit("b", "new")]
            },
        ) as call:
            rows = self.host.compare("acme/x", "v1.0.0", "master")

        self.assertIn("/repository/compare?from=v1.0.0&to=master", call.call_args[0][1])
        self.assertEqual([r.sha for r in rows], ["b", "a"])

        with mock.patch.object(
            rest, "call", return_value={"content": encoded(TOML)}
        ) as call:
            self.assertEqual(
                self.host.file("acme/x", "master", "apps/api/platform.toml"), TOML
            )

        self.assertIn(
            "/repository/files/apps%2Fapi%2Fplatform.toml?ref=master",
            call.call_args[0][1],
        )

        with mock.patch.object(rest, "call", side_effect=rest.Missing("404")):
            self.assertIsNone(self.host.file("acme/x", "master", "platform.toml"))


class BitbucketReadsTest(unittest.TestCase):
    def setUp(self):
        self.host = SourceBitbucket(repo="acme/x", token="t")

    def commit(self, sha, message):
        return {
            "hash": sha,
            "message": message,
            "author": {"raw": "Ada <ada@x>"},
            "date": "2026-11-27T10:00:00+00:00",
        }

    def test_commits_compare_and_file(self):
        with mock.patch.object(
            rest, "call", return_value={"values": [self.commit("b", "feat: b\n")]}
        ):
            rows = self.host.commits("acme/x", "master", 1)

        self.assertEqual(
            (rows[0].sha, rows[0].subject, rows[0].author), ("b", "feat: b", "Ada")
        )

        with mock.patch.object(
            rest,
            "get_values",
            return_value=[self.commit("b", "new"), self.commit("a", "old")],
        ) as values:
            rows = self.host.compare("acme/x", "v1.0.0", "master")

        self.assertIn("/commits/master?exclude=v1.0.0", values.call_args[0][0])
        self.assertEqual([r.sha for r in rows], ["b", "a"])

        with mock.patch.object(rest, "text", return_value=TOML) as text:
            self.assertEqual(self.host.file("acme/x", "master", "platform.toml"), TOML)

        self.assertIn(
            "/repositories/acme/x/src/master/platform.toml", text.call_args[0][0]
        )


class ListingTest(unittest.TestCase):
    def test_github_lists_the_files_of_a_directory(self):
        host = SourceGithub(repo="acme/x", token="ghp")

        with mock.patch.object(
            rest,
            "call",
            return_value=[
                {"type": "file", "path": ".github/workflows/gitflow.yml"},
                {"type": "dir", "path": ".github/workflows/old"},
            ],
        ) as call:
            names = host.listing("acme/x", "main", ".github/workflows")

        self.assertIn(
            "/repos/acme/x/contents/.github/workflows?ref=main", call.call_args[0][1]
        )
        self.assertEqual(names, [".github/workflows/gitflow.yml"])

        with mock.patch.object(rest, "call", side_effect=rest.Missing("404")):
            self.assertEqual(host.listing("acme/x", "main", ".github/workflows"), [])

        with mock.patch.object(rest, "call", return_value={"type": "file"}):
            self.assertEqual(host.listing("acme/x", "main", "README.md"), [])

    def test_gitlab_lists_the_blobs_of_a_tree(self):
        host = SourceGitlab(repo="acme/x", token="glpat")

        with mock.patch.object(
            rest,
            "get_pages",
            return_value=[
                {"type": "blob", "path": "ci/a.yml"},
                {"type": "tree", "path": "ci/sub"},
            ],
        ) as pages:
            names = host.listing("acme/x", "main", "ci")

        self.assertIn(
            "/projects/acme%2Fx/repository/tree?path=ci&ref=main", pages.call_args[0][0]
        )
        self.assertEqual(names, ["ci/a.yml"])

        with mock.patch.object(rest, "get_pages", side_effect=rest.Missing("404")):
            self.assertEqual(host.listing("acme/x", "main", "ci"), [])

    def test_bitbucket_lists_the_files_of_a_directory(self):
        host = SourceBitbucket(repo="acme/x", token="t")

        with mock.patch.object(
            rest,
            "get_values",
            return_value=[
                {"type": "commit_file", "path": "ci/a.yml"},
                {"type": "commit_directory", "path": "ci/sub"},
            ],
        ) as values:
            names = host.listing("acme/x", "main", "ci")

        self.assertIn("/repositories/acme/x/src/main/ci/", values.call_args[0][0])
        self.assertEqual(names, ["ci/a.yml"])

        with mock.patch.object(rest, "get_values", side_effect=rest.Missing("404")):
            self.assertEqual(host.listing("acme/x", "main", "ci"), [])


class RestMissingTest(unittest.TestCase):
    def not_found(self, *args, **kwargs):
        raise urllib.error.HTTPError(
            "https://x", 404, "Not Found", {}, io.BytesIO(b'{"message": "Not Found"}')
        )

    def test_a_404_is_missing_and_text_answers_none(self):
        with mock.patch.object(rest.destination, "urlopen", side_effect=self.not_found):
            with self.assertRaises(rest.Missing):
                rest.call("GET", "https://x", {})

            self.assertIsNone(rest.text("https://x", {}))


class TagsTest(unittest.TestCase):
    def test_github_reads_annotated_and_lightweight_tags_in_one_query(self):
        answer = {
            "data": {
                "repository": {
                    "refs": {
                        "nodes": [
                            {
                                "name": "v1.1.0",
                                "target": {
                                    "__typename": "Tag",
                                    "oid": "tagobj",
                                    "message": "chore(release): 1.1.0\n",
                                    "tagger": {"date": "2026-11-27T12:00:00Z"},
                                    "target": {"oid": "c2"},
                                },
                            },
                            {
                                "name": "v1.0.0",
                                "target": {
                                    "__typename": "Commit",
                                    "oid": "c1",
                                    "committedDate": "2026-11-20T09:00:00Z",
                                    "message": "fix: x\n\nbody",
                                },
                            },
                        ]
                    }
                }
            }
        }

        with mock.patch.object(rest, "call", return_value=answer) as call:
            tags = SourceGithub(repo="acme/x", token="ghp").tags("acme/x")

        self.assertEqual(
            call.call_args[0][:2], ("POST", "https://api.github.com/graphql")
        )
        self.assertEqual(
            call.call_args[0][3]["variables"], {"owner": "acme", "name": "x"}
        )
        self.assertEqual(
            [(t.name, t.sha, t.subject, t.date.day) for t in tags],
            [
                ("v1.1.0", "c2", "chore(release): 1.1.0", 27),
                ("v1.0.0", "c1", "fix: x", 20),
            ],
        )

    def test_github_graphql_errors_raise(self):
        with (
            mock.patch.object(
                rest, "call", return_value={"errors": [{"message": "no"}]}
            ),
            self.assertRaises(ProviderError),
        ):
            SourceGithub(repo="acme/x", token="ghp").tags("acme/x")

    def test_gitlab_and_bitbucket_tags(self):
        gitlab = [
            {
                "name": "v1.0.0",
                "message": "",
                "created_at": None,
                "commit": {
                    "id": "c1",
                    "title": "fix: x",
                    "created_at": "2026-11-20T09:00:00Z",
                },
            }
        ]

        with mock.patch.object(rest, "get_pages", return_value=gitlab) as pages:
            tags = SourceGitlab(repo="acme/x", token="t").tags("acme/x")

        self.assertIn(
            "/repository/tags?order_by=updated&sort=desc", pages.call_args[0][0]
        )
        self.assertEqual(
            (tags[0].sha, tags[0].subject, tags[0].date.day), ("c1", "fix: x", 20)
        )

        bitbucket = [
            {
                "name": "v1.0.0",
                "target": {
                    "hash": "c1",
                    "date": "2026-11-20T09:00:00+00:00",
                    "message": "fix: x\n",
                },
            }
        ]

        with mock.patch.object(rest, "get_values", return_value=bitbucket):
            tags = SourceBitbucket(repo="acme/x", token="t").tags("acme/x")

        self.assertEqual((tags[0].sha, tags[0].subject), ("c1", "fix: x"))

    def test_commits_touching_a_path(self):
        with mock.patch.object(rest, "call", return_value=[]) as call:
            SourceGithub(repo="acme/x", token="ghp").commits(
                "acme/x", "master", 100, path="platform.toml"
            )

        self.assertIn("&path=platform.toml", call.call_args[0][1])

        with mock.patch.object(rest, "call", return_value=[]) as call:
            SourceGitlab(repo="acme/x", token="t").commits(
                "acme/x", "master", 100, path="platform.toml"
            )

        self.assertIn("&path=platform.toml", call.call_args[0][1])

        with mock.patch.object(rest, "call", return_value={"values": []}) as call:
            SourceBitbucket(repo="acme/x", token="t").commits(
                "acme/x", "master", 100, path="platform.toml"
            )

        self.assertIn("&path=platform.toml", call.call_args[0][1])


class CreateRepositoryTest(unittest.TestCase):
    def test_a_repository_that_already_exists_is_refused(self):
        cases = (
            (
                SourceGitlab(repo="acme/x", token="glp"),
                [{"username": "acme"}],
                "→ 400: has already been taken",
                "GitLab",
            ),
            (
                SourceBitbucket(repo="acme/x", token="bb", username="me"),
                [],
                "→ 400: Repository with this Slug and Owner already exists.",
                "Bitbucket",
            ),
        )

        for host, answers, refusal, name in cases:
            with self.subTest(host=name):
                replies = iter([*answers, ProviderError(refusal)])

                def answer(*args, replies=replies, **kwargs):
                    reply = next(replies)
                    if isinstance(reply, Exception):
                        raise reply
                    return reply

                with (
                    mock.patch.object(rest, "call", side_effect=answer),
                    self.assertRaises(ProviderError) as caught,
                ):
                    host.create_repository("acme/x")

                self.assertIn(f"acme/x already exists on {name}", str(caught.exception))


class AdoptEmptyGithubRepositoryTest(unittest.TestCase):
    def answers(self, branches):
        replies = iter(
            [
                {"login": "acme"},
                ProviderError("→ 422: name already exists on this account"),
                branches,
            ]
        )

        def answer(*args, **kwargs):
            reply = next(replies)

            if isinstance(reply, Exception):
                raise reply

            return reply

        return answer

    def test_an_existing_empty_repository_is_adopted(self):
        host = SourceGithub(repo="acme/x", token="ghp")

        with mock.patch.object(rest, "call", side_effect=self.answers([])) as call:
            url = host.create_repository("acme/x")

        self.assertEqual(url, "https://github.com/acme/x.git")
        self.assertIn("/repos/acme/x/branches", call.call_args[0][1])

    def test_an_existing_repository_with_commits_is_refused(self):
        host = SourceGithub(repo="acme/x", token="ghp")

        with (
            mock.patch.object(
                rest, "call", side_effect=self.answers([{"name": "main"}])
            ),
            self.assertRaises(ProviderError) as caught,
        ):
            host.create_repository("acme/x")

        self.assertIn(
            "acme/x already exists on GitHub and has commits", str(caught.exception)
        )
        self.assertIn("projects_install", str(caught.exception))

    def test_gh_adopts_an_existing_empty_repository(self):
        host = SourceGithub(repo="acme/x")
        refused = subprocess.CompletedProcess(
            [], 1, "", "GraphQL: Name already exists on this account (createRepository)"
        )

        with (
            mock.patch.object(subprocess, "run", return_value=refused),
            mock.patch.object(host, "is_empty", return_value=True),
        ):
            url = host.create_repository("acme/x")

        self.assertEqual(url, "https://github.com/acme/x.git")
