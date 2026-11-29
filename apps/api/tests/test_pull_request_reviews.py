"""A sync reads the first commit, first review and approval of the pull requests not read yet or changed since."""

from __future__ import annotations

import unittest
from datetime import datetime, timedelta

from tests.test_access import GateCase

try:
    from fastapi.testclient import TestClient
except ImportError:
    TestClient = None

AT = datetime(2026, 11, 27, 12, 0, 0)


@unittest.skipUnless(TestClient, "fastapi is not installed")
class ReviewCollectionTest(GateCase):
    def test_a_sync_reads_the_reviews_of_new_or_changed_pull_requests(self):
        from action_platform.core.context import PullRequestReview
        from action_platform.core.rest import RateLimited
        from app.core.db.database import within
        from app.core.db.models import PullRequest
        from app.services.activity.imports import service

        self.register()
        asked = []

        class Host:
            def pull_request_review(self, repo, number, author=None):
                asked.append((repo, number, author))

                if number == 3:
                    raise RateLimited("spent")

                return PullRequestReview(
                    AT - timedelta(days=3), AT - timedelta(days=1), True
                )

        self.patch(
            service.ActivityService,
            "source_for",
            staticmethod(lambda creds, repo: Host()),
        )
        self.patch(service, "now", lambda: AT)

        def row(number, state, updated, reviewed=None, merged=None):
            return PullRequest(
                id=f"pr{number}",
                app_id="a1",
                number=number,
                title="t",
                url="u",
                author="ada",
                head="feature/1-x",
                base="main",
                state=state,
                draft=False,
                created_at=AT - timedelta(days=5),
                updated_at=updated,
                merged_at=merged,
                source="github",
                reviewed_at=reviewed,
            )

        with self.app.state.db.session() as s:
            s.add(
                row(1, "merged", AT - timedelta(days=1), merged=AT - timedelta(days=1))
            )
            s.add(
                row(2, "open", AT - timedelta(hours=1), reviewed=AT - timedelta(days=2))
            )
            s.add(
                row(4, "open", AT - timedelta(days=3), reviewed=AT - timedelta(days=2))
            )
            s.add(row(5, "closed", AT - timedelta(days=1)))
            s.add(
                row(
                    6,
                    "merged",
                    AT - timedelta(days=200),
                    merged=AT - timedelta(days=200),
                )
            )
            s.add(row(3, "open", AT - timedelta(days=4)))

        with self.app.state.db.session() as s:
            done = service.ActivityService(within(s)).sync_reviews(
                "a1", object(), "acme/x"
            )
            s.commit()

        with self.app.state.db.session() as s:
            first = s.get(PullRequest, "pr1")

            self.assertEqual(done, 2)
            self.assertEqual([n for _, n, _ in asked], [2, 1, 3])
            self.assertEqual(asked[0][2], "ada")
            self.assertEqual(first.first_commit_at, AT - timedelta(days=3))
            self.assertEqual(first.first_review_at, AT - timedelta(days=1))
            self.assertTrue(first.approved)
            self.assertEqual(first.reviewed_at, AT)
            self.assertIsNone(s.get(PullRequest, "pr3").reviewed_at)
            self.assertIsNone(s.get(PullRequest, "pr6").reviewed_at)
