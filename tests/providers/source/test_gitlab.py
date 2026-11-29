"""action_platform.providers.source.gitlab — deleting a repository the host only schedules for deletion, opening a merge request."""

from __future__ import annotations

import unittest
from unittest import mock

from action_platform.core.exception import ProviderError
from action_platform.providers.source import rest
from action_platform.providers.source.gitlab import SourceGitlab


class Calls:
    def __init__(self, answers):
        self.answers = answers
        self.seen = []

    def __call__(self, method, url, headers, body=None, ok=(200, 201, 204)):
        self.seen.append((method, url.split("/api/v4")[1], ok))
        answer = self.answers.get((method, self.seen[-1][1]))

        if isinstance(answer, Exception):
            raise answer

        return answer


class DeleteRepositoryTest(unittest.TestCase):
    def host(self):
        return SourceGitlab(repo="ada/x", token="tok")

    def run_delete(self, answers):
        calls = Calls(answers)

        with mock.patch.object(rest, "call", calls):
            self.host().delete_repository("ada/playground-empty")

        return calls.seen

    def test_a_202_is_accepted_and_the_scheduled_project_is_removed_for_good(self):
        seen = self.run_delete(
            {
                ("GET", "/projects/ada%2Fplayground-empty"): {"id": 7},
                ("GET", "/projects/7"): {
                    "id": 7,
                    "marked_for_deletion_on": "2026-11-29",
                    "path_with_namespace": "ada/playground-empty-deletion_scheduled-7",
                },
            }
        )

        self.assertEqual(seen[1], ("DELETE", "/projects/7", (200, 202, 204)))
        self.assertEqual(
            seen[-1][1],
            "/projects/7?permanently_remove=true&full_path=ada%2Fplayground-empty-deletion_scheduled-7",
        )

    def test_a_project_deleted_at_once_is_not_removed_twice(self):
        seen = self.run_delete(
            {
                ("GET", "/projects/ada%2Fplayground-empty"): {"id": 7},
                ("GET", "/projects/7"): {"id": 7, "path_with_namespace": "ada/x"},
            }
        )

        self.assertEqual([m for m, _, _ in seen].count("DELETE"), 1)

    def test_a_refused_permanent_removal_leaves_the_scheduled_deletion_standing(self):
        seen = self.run_delete(
            {
                ("GET", "/projects/ada%2Fplayground-empty"): {"id": 7},
                ("GET", "/projects/7"): {
                    "marked_for_deletion_on": "2026-11-29",
                    "path_with_namespace": "ada/x-deletion_scheduled-7",
                },
                (
                    "DELETE",
                    "/projects/7?permanently_remove=true&full_path=ada%2Fx-deletion_scheduled-7",
                ): ProviderError("DELETE → 403: refused"),
            }
        )

        self.assertEqual(len(seen), 4)

    def test_a_project_already_pending_deletion_is_removed_for_good(self):
        pending = {
            "id": 7,
            "marked_for_deletion_on": "2026-11-29",
            "path_with_namespace": "ada/playground-empty-deletion_scheduled-7",
        }
        seen = self.run_delete(
            {
                ("GET", "/projects/ada%2Fplayground-empty"): pending,
                ("GET", "/projects/7"): pending,
            }
        )

        self.assertNotIn(("DELETE", "/projects/7", (200, 202, 204)), seen)
        self.assertEqual(
            seen[-1][1],
            "/projects/7?permanently_remove=true&full_path=ada%2Fplayground-empty-deletion_scheduled-7",
        )

    def test_already_marked_for_deletion_goes_on_to_the_permanent_removal(self):
        seen = self.run_delete(
            {
                ("GET", "/projects/ada%2Fplayground-empty"): {"id": 7},
                ("DELETE", "/projects/7"): ProviderError(
                    "DELETE → 400: Project has already been marked for deletion"
                ),
                ("GET", "/projects/7"): {
                    "marked_for_deletion_on": "2026-11-29",
                    "path_with_namespace": "ada/x-deletion_scheduled-7",
                },
            }
        )

        self.assertEqual(
            seen[-1][1],
            "/projects/7?permanently_remove=true&full_path=ada%2Fx-deletion_scheduled-7",
        )

    def test_a_missing_project_is_already_gone(self):
        seen = self.run_delete(
            {
                ("GET", "/projects/ada%2Fplayground-empty"): ProviderError(
                    "GET → 404: Not found"
                )
            }
        )

        self.assertEqual(len(seen), 1)

    def test_other_failures_surface(self):
        calls = Calls(
            {
                ("GET", "/projects/ada%2Fplayground-empty"): ProviderError(
                    "GET → 500: boom"
                )
            }
        )

        with (
            mock.patch.object(rest, "call", calls),
            self.assertRaises(ProviderError),
        ):
            self.host().delete_repository("ada/playground-empty")


class OpenMergeRequestTest(unittest.TestCase):
    def open(self, answers, draft=False):
        calls = Recorder(answers)

        with mock.patch.object(rest, "call", calls):
            ref = SourceGitlab(repo="acme/sub/web", token="tok").open_pr(
                None,
                "develop",
                "bugfix/20261128-security-axios",
                "fix(security): bump axios",
                "body",
                draft,
            )

        return ref, calls.bodies

    def test_opens_the_merge_request_against_the_base(self):
        ref, bodies = self.open(
            {
                ("POST", "/projects/acme%2Fsub%2Fweb/merge_requests"): {
                    "iid": 12,
                    "web_url": "https://gitlab.com/acme/sub/web/-/merge_requests/12",
                }
            }
        )

        self.assertEqual(
            (ref.number, ref.url),
            (12, "https://gitlab.com/acme/sub/web/-/merge_requests/12"),
        )
        self.assertEqual(
            bodies[0],
            {
                "source_branch": "bugfix/20261128-security-axios",
                "target_branch": "develop",
                "title": "fix(security): bump axios",
                "description": "body",
            },
        )

    def test_a_draft_is_titled_as_one(self):
        _, bodies = self.open(
            {
                ("POST", "/projects/acme%2Fsub%2Fweb/merge_requests"): {
                    "iid": 1,
                    "web_url": "u",
                }
            },
            draft=True,
        )

        self.assertEqual(bodies[0]["title"], "Draft: fix(security): bump axios")

    def test_an_open_merge_request_of_the_branch_is_answered(self):
        ref, _ = self.open(
            {
                ("POST", "/projects/acme%2Fsub%2Fweb/merge_requests"): ProviderError(
                    "POST → 409: Another open merge request already exists for this source branch"
                ),
                (
                    "GET",
                    "/projects/acme%2Fsub%2Fweb/merge_requests?state=opened&source_branch=bugfix/20261128-security-axios",
                ): [
                    {
                        "iid": 9,
                        "web_url": "https://gitlab.com/acme/sub/web/-/merge_requests/9",
                    }
                ],
            }
        )

        self.assertEqual(ref.number, 9)

    def test_other_refusals_surface(self):
        with self.assertRaises(ProviderError):
            self.open(
                {
                    (
                        "POST",
                        "/projects/acme%2Fsub%2Fweb/merge_requests",
                    ): ProviderError("POST → 403: forbidden")
                }
            )


class Recorder(Calls):
    def __init__(self, answers):
        super().__init__(answers)
        self.bodies = []

    def __call__(self, method, url, headers, body=None, ok=(200, 201, 204)):
        self.bodies.append(body)

        return super().__call__(method, url, headers, body, ok)
