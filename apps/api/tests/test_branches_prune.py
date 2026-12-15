from __future__ import annotations

import json
from unittest import mock

from action_platform.core.context import CommitRow, PullRequestRow
from action_platform.core.flow.hosted.remote import RemoteRefs
from app.core.db.models import Job
from app.schemas import SourceCredentials
from app.services.jobs.kinds import Kind
from tests.test_access import GateCase


def pr(number, head, state, sha, base="develop"):
    return PullRequestRow(
        number=number,
        title="t",
        url=None,
        author=None,
        head=head,
        base=base,
        state=state,
        draft=False,
        created_at=None,
        updated_at=None,
        merged_at=None,
        source="fake",
        head_sha=sha,
    )


class Host:
    def __init__(self):
        self.deleted: list[str] = []
        self.rules = {"feature/7-ruled"}

    def pull_requests(self, repo, since=None):
        return [
            pr(1, "feature/1-done", "merged", "t1"),
            pr(2, "feature/2-open", "open", "t2"),
            pr(3, "feature/3-ahead", "merged", "h3"),
            pr(5, "feature/5-closed", "closed", "t5"),
            pr(7, "feature/7-ruled", "merged", "t7"),
            pr(9, "develop", "merged", "d1", base="main"),
            pr(10, "main", "merged", "m1", base="develop"),
        ]

    def compare(self, repo, base, head):
        if base == "main":
            return [CommitRow("c1", "feat: x", None, None)]

        return [CommitRow("c2", "feat: more", None, None)] if base == "h3" else []

    def commits(self, repo, ref, limit=50, path=None):
        return [CommitRow("c1", "feat: x", None, None)]

    def file(self, repo, ref, path):
        return None

    def listing(self, repo, ref, path):
        return []

    def tags(self, repo):
        return []

    def deletes_merged_heads(self):
        return False

    def keep_merged_heads(self):
        return None

    def blocks_deletion(self, branch):
        return branch in self.rules

    def delete_branch(self, branch):
        self.deleted.append(branch)


REFS = RemoteRefs(
    branches={
        "main": "m1",
        "develop": "d1",
        "feature/1-done": "t1",
        "feature/2-open": "t2",
        "feature/3-ahead": "t3",
        "feature/5-closed": "t5",
        "feature/7-ruled": "t7",
    },
    default_branch="main",
)


class PruneCase(GateCase):
    def setUp(self):
        super().setUp()
        self.project = self.client.post(
            "/api/v1/projects", json={"name": "Web"}, headers=self.h()
        ).json()
        self.app_row = self.client.post(
            f"/api/v1/projects/{self.project['id']}/apps",
            json={"url": self.url},
            headers=self.h(),
        ).json()
        self.host = Host()

        for target, value in (
            ("build_source_host", lambda *a, **k: self.host),
            ("host_refs", lambda url, credentials: REFS),
        ):
            patch = mock.patch(f"app.services.projects.branches.{target}", value)
            patch.start()
            self.addCleanup(patch.stop)

        creds = mock.patch(
            "app.services.projects.branches.HostCredentials.for_app",
            lambda *a, **k: SourceCredentials(kind="github", token="t"),
        )
        creds.start()
        self.addCleanup(creds.stop)
        path = mock.patch(
            "app.services.projects.branches.GitUrl", lambda url: mock.Mock(path="a/b")
        )
        path.start()
        self.addCleanup(path.stop)

    def url_of(self, tail):
        return f"/api/v1/projects/{self.project['id']}/apps/{self.app_row['id']}/{tail}"

    def prune(self, **body):
        return self.client.post(
            self.url_of("branches/prune"), json=body, headers=self.h()
        )

    def jobs(self):
        with self.app.state.db.session() as s:
            return s.query(Job).filter(Job.kind == Kind.BRANCHES_PRUNE).count()


class PruneTest(PruneCase):
    def test_the_status_lists_each_branch_with_its_pull_request(self):
        rows = {
            r["name"]: r
            for r in self.client.get(
                self.url_of("branch-status"), headers=self.h()
            ).json()
        }

        self.assertEqual(rows["feature/1-done"]["pr_state"], "merged")
        self.assertTrue(rows["feature/1-done"]["tip_is_pr_head"])
        self.assertFalse(rows["feature/3-ahead"]["tip_is_pr_head"])
        self.assertTrue(rows["main"]["default"])

    def test_a_dry_run_lists_what_would_go_and_deletes_nothing(self):
        found = self.prune()

        self.assertEqual(found.status_code, 200, found.text)
        listed = [b["branch"] for b in found.json()["apps"][0]["branches"]]
        self.assertEqual(listed, ["feature/1-done"])
        self.assertEqual(self.host.deleted, [])
        self.assertEqual(self.jobs(), 0)

    def test_a_real_run_deletes_only_the_safe_branches_and_is_audited(self):
        found = self.prune(dry_run=False)

        self.assertEqual(found.status_code, 200, found.text)
        self.assertEqual(self.host.deleted, ["feature/1-done"])
        self.assertEqual(found.json()["total"], 1)
        self.assertEqual(self.jobs(), 1)

    def test_the_default_protected_open_ahead_and_ruled_branches_are_never_deleted(
        self,
    ):
        self.prune(dry_run=False, include_closed=True)

        for kept in (
            "main",
            "develop",
            "feature/2-open",
            "feature/3-ahead",
            "feature/7-ruled",
        ):
            self.assertNotIn(kept, self.host.deleted)

    def test_closed_branches_are_deleted_only_on_request_and_first(self):
        listed = self.prune(include_closed=True).json()["apps"][0]["branches"]

        self.assertEqual(
            [b["branch"] for b in listed], ["feature/5-closed", "feature/1-done"]
        )

    def test_the_organization_run_covers_every_app(self):
        found = self.client.post(
            "/api/v1/branches/prune", json={"dry_run": False}, headers=self.h()
        ).json()

        self.assertEqual(found["total"], 1)
        self.assertEqual(self.host.deleted, ["feature/1-done"])

    def test_the_audit_records_who_asked(self):
        self.prune(dry_run=False)

        with self.app.state.db.session() as s:
            job = s.query(Job).filter(Job.kind == Kind.BRANCHES_PRUNE).one()

            self.assertEqual(json.loads(job.result)["deleted"], ["feature/1-done"])
