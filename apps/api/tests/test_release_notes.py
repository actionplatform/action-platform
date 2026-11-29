"""AI release notes on a FakeProvider: the registered task on an existing tag, its answer written into the host release only on apply, and the release flow with AI on, off and failing."""

from __future__ import annotations

import json
from contextlib import contextmanager
from unittest import mock

from action_platform.core.context import ChangeText, CommitRow, ReleaseRow, TagRow
from action_platform.core.release import changelog
from action_platform.core.release.components import Component
from action_platform.core.release.release import ReleasePlan
from action_platform.core.remote_view import HostView
from action_platform.providers.ai import FakeProvider
from app.core.errors import Invalid, NotFound
from app.services.ai import AiTasks, ProviderFactory, payload_of, task_spec
from app.services.jobs.kinds import Kind
from app.services.jobs.queue import JobQueue
from app.services.releases import ReleaseNotesService
from tests.support import seat_everywhere
from tests.test_access import GateCase

KEY = "xai-0123456789abcdefWXYZ"


def row(sha: str, message: str) -> CommitRow:
    return CommitRow(
        sha=sha,
        subject=message.split("\n", 1)[0],
        author=None,
        date=None,
        message=message,
    )


class Host:
    def __init__(self):
        self.rows = [
            row(
                "aaaaaaa1",
                "feat(api)!: drop the v0 routes (#12)\n\nBREAKING CHANGE: call /api/v1",
            ),
            row("bbbbbbb2", "fix: login loops on an expired session"),
        ]
        self.body = "## v2.0.0 — 2026-11-01\n\n### Bug Fixes\n- login loops"
        self.updated: list[tuple] = []
        self.compared: list[tuple] = []

    def tags(self, repo):
        return [
            TagRow("v2.0.0", "s2", None, None),
            TagRow("v1.0.0", "s1", None, None),
        ]

    def compare(self, repo, base, head):
        self.compared.append((base, head))

        return self.rows

    def commits(self, repo, ref, limit=50, path=None):
        return []

    def file(self, repo, ref, path):
        return None

    def listing(self, repo, ref, path):
        return []

    def tree(self, repo, ref):
        return []

    def archive(self, repo, ref, dest):
        return None

    def change_request(self, repo, number):
        if number == 12:
            return ChangeText(12, "Drop v0", "Closes #4", "https://h/pull/12")

        return None

    def issue(self, repo, number):
        return ChangeText(4, "v0 confuses", "", None) if number == 4 else None

    def release_of(self, repo, tag):
        return ReleaseRow(
            tag=tag,
            name=tag,
            body=self.body,
            url=f"https://h/releases/{tag}",
            author=None,
            sha=None,
            prerelease=False,
            draft=False,
            published_at=None,
            source="fake",
        )

    def update_release(self, repo, tag, body):
        self.updated.append((tag, body))


NOTES = {
    "headline": "Version 2 drops the old API.",
    "breaking": [
        {
            "text": "The v0 routes are gone.",
            "refs": ["pr:12"],
            "migration": "Call /api/v1.",
        }
    ],
    "fixes": [
        {"text": "Login no longer loops.", "refs": ["commit:bbbbbbb"]},
        {"text": "Dark mode everywhere.", "refs": ["pr:999"]},
    ],
}
HONEST = {**NOTES, "fixes": NOTES["fixes"][:1]}


class NotesCase(GateCase):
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
        self.fake = FakeProvider(answers=[NOTES, HONEST])
        fake = self.fake

        class Factory(ProviderFactory):
            def for_organization(self, organization_id):
                return fake if super().for_organization(organization_id) else None

        self.factory = Factory

        @contextmanager
        def head(tasks, organization, app):
            yield HostView(self.host, "a/b", "main")

        patch = mock.patch.object(AiTasks, "_head", head)
        patch.start()
        self.addCleanup(patch.stop)

    def enable(self):
        saved = self.client.put(
            "/api/v1/settings/ai",
            json={"enabled": True, "api_key": KEY},
            headers=self.h(),
        )
        assert saved.status_code == 200, saved.text

    def rows(self):
        from app.core.db.models import App, Organization

        with self.app.state.db.session() as s:
            return (
                s.get(Organization, self.org["id"]),
                s.get(App, self.app_row["id"]),
            )

    def run_task(self, tag="v2.0.0") -> str:
        organization, app = self.rows()
        queue = JobQueue(self.app.state.db)
        payload = payload_of(
            organization.id, app, "release_notes", {"tag": tag}, self.user_id
        )
        job = queue.enqueue(
            Kind.AI_TASK, payload, organization_id=organization.id, app_id=app.id
        )
        tasks = AiTasks(
            self.app.state.db, self.app.state.sealer, None, factory=self.factory
        )
        outcome = tasks.run({**payload, "job_id": job.id})
        queue.finish(job.id, outcome)

        return outcome["result_id"]

    def notes_url(self, tag="v2.0.0") -> str:
        return f"/api/v1/projects/{self.project['id']}/apps/{self.app_row['id']}/releases/{tag}/notes"


class ReleaseNotesTest(NotesCase):
    def test_the_task_is_registered_behind_app_release(self):
        self.assertEqual(task_spec("release_notes").permission, "app.release")

    def test_the_task_reads_the_tag_since_the_one_before_and_drops_an_invented_bullet(
        self,
    ):
        self.enable()
        from app.core.db.models import AiResult

        with self.app.state.db.session() as s:
            value = json.loads(s.get(AiResult, self.run_task()).output)["value"]

        self.assertEqual(self.host.compared, [("v1.0.0", "v2.0.0")])
        self.assertEqual(
            [f["text"] for f in value["fixes"]], ["Login no longer loops."]
        )
        sent = {i.ref for i in self.fake.requests[0].inputs}
        self.assertTrue(
            {"pr:12", "issue:4", "commit:aaaaaaa", "changelog", "breaking"} <= sent
        )
        self.assertEqual(self.host.updated, [])

    def test_apply_writes_the_notes_above_the_release_changelog_and_is_audited(self):
        self.enable()
        result_id = self.run_task()
        applied = self.client.post(
            self.notes_url(),
            json={"result_id": result_id, "dry_run": False},
            headers=self.h(),
        )

        self.assertEqual(applied.status_code, 200, applied.text)
        tag, body = self.host.updated[0]
        self.assertEqual(tag, "v2.0.0")
        self.assertTrue(body.startswith("Version 2 drops the old API."))
        self.assertIn("- The v0 routes are gone. ([#12](https://h/pull/12))", body)
        self.assertIn("  - Migration: Call /api/v1.", body)
        self.assertNotIn("Dark mode", body)
        self.assertEqual(changelog.entry_of(body), self.host.body)

        from app.core.db.models import Job

        with self.app.state.db.session() as s:
            audit = s.query(Job).filter(Job.kind == Kind.RELEASE_NOTES).one()
            self.assertEqual(json.loads(audit.payload)["body"]["result_id"], result_id)

    def test_a_dry_run_answers_the_body_and_writes_nothing(self):
        self.enable()
        result_id = self.run_task()
        preview = self.client.post(
            self.notes_url(), json={"result_id": result_id}, headers=self.h()
        ).json()

        self.assertTrue(preview["dry_run"])
        self.assertTrue(preview["body"].startswith("Version 2 drops the old API."))
        self.assertEqual(self.host.updated, [])

        from app.core.db.models import Job

        with self.app.state.db.session() as s:
            self.assertEqual(
                s.query(Job).filter(Job.kind == Kind.RELEASE_NOTES).count(), 0
            )

    def test_applying_again_keeps_one_changelog(self):
        self.enable()
        result_id = self.run_task()
        self.client.post(
            self.notes_url(),
            json={"result_id": result_id, "dry_run": False},
            headers=self.h(),
        )
        self.host.body = self.host.updated[0][1]
        self.client.post(
            self.notes_url(),
            json={"result_id": result_id, "dry_run": False},
            headers=self.h(),
        )

        self.assertEqual(self.host.updated[1][1].count(changelog.MARK), 1)

    def test_apply_refuses_notes_citing_nothing_of_the_tag_or_an_unknown_result(self):
        self.enable()
        result_id = self.run_task()

        other = self.client.post(
            self.notes_url("v1.0.0"),
            json={"result_id": result_id, "dry_run": False},
            headers=self.h(),
        )
        missing = self.client.post(
            self.notes_url(), json={"result_id": "nope"}, headers=self.h()
        )

        self.assertEqual(other.status_code, 400)
        self.assertEqual(missing.status_code, 404)
        self.assertEqual(self.host.updated, [])

    def test_apply_needs_app_release(self):
        self.enable()
        result_id = self.run_task()

        with self.app.state.db.session() as s:
            seat_everywhere(s, "viewer")

        self.assertEqual(
            self.client.post(
                self.notes_url(),
                json={"result_id": result_id, "dry_run": False},
                headers=self.h(),
            ).status_code,
            403,
        )
        self.assertEqual(self.host.updated, [])

    def test_a_tag_the_remote_lacks_is_not_found(self):
        from app.services.releases.notes import release_input

        with self.assertRaises(NotFound):
            release_input(self.host, "a/b", "v9.9.9")

        from app.services.ai import AiSource

        organization, app = self.rows()

        with self.assertRaises(Invalid):
            task_spec("release_notes").source(
                AiSource(organization, app, {}, HostView(self.host, "a/b", "main"))
            )


class ReleaseFlowTest(NotesCase):
    def plan(self) -> ReleasePlan:
        return ReleasePlan(
            component=Component(),
            current="1.0.0",
            next="2.0.0",
            tag="v2.0.0",
            prerelease=False,
            changelog="## v2.0.0 — 2026-11-29\n\n### Bug Fixes\n- login loops\n",
            base="main",
            since="v1.0.0",
        )

    def describer(self, factory=None):
        organization, app = self.rows()
        service = ReleaseNotesService(self.app.state.db, self.app.state.sealer, None)

        with (
            mock.patch(
                "app.services.releases.notes.ProviderFactory",
                factory or self.factory,
            ),
            mock.patch(
                "app.services.releases.notes.host_reader", return_value=self.host
            ),
        ):
            return service.describer(
                organization, app, None, "https://github.com/a/b.git"
            )

    def test_with_ai_off_the_release_gets_no_describer(self):
        self.assertIsNone(self.describer())
        self.assertEqual(self.fake.requests, [])

    def test_with_ai_on_the_new_release_gets_grounded_notes_and_its_usage_counted(
        self,
    ):
        self.enable()
        describe = self.describer()

        with mock.patch("app.services.releases.notes.ProviderFactory", self.factory):
            body = describe(self.plan())

        self.assertTrue(body.startswith("Version 2 drops the old API."))
        self.assertNotIn("Dark mode", body)
        self.assertEqual(self.host.compared, [("v1.0.0", "main")])
        usage = self.client.get("/api/v1/settings/ai", headers=self.h()).json()["usage"]
        self.assertEqual(usage["total"], 300)

    def test_a_refused_answer_leaves_the_changelog(self):
        from action_platform.abc.ai import AIProviderError

        self.enable()
        self.fake.answers = [AIProviderError("no", "refused")]
        describe = self.describer()

        with mock.patch("app.services.releases.notes.ProviderFactory", self.factory):
            self.assertIsNone(describe(self.plan()))

    def test_a_dry_run_release_job_asks_for_no_notes(self):
        from app.repositories.workspace.source import get_registry
        from app.services.jobs.handlers import JobHandlers

        self.enable()
        seen: list = []

        def release(service, id, body, describe=None):
            seen.append(describe)

            return {"current": "1.0.0", "next": "1.0.1", "changelog": ""}

        handlers = JobHandlers(self.app.state.db, self.app.state.sealer, get_registry())

        with (
            mock.patch("app.services.jobs.handlers.ReleasesService.release", release),
            mock.patch.object(ReleaseNotesService, "describer") as describer,
        ):
            handlers.release(
                {
                    "registry_id": self.app_row["registry_id"],
                    "app_id": self.app_row["id"],
                    "organization_id": self.org["id"],
                    "path": "jobs",
                    "body": {"level": "patch", "dry_run": True},
                }
            )

        self.assertEqual(seen, [None])
        describer.assert_not_called()
