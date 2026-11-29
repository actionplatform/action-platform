from __future__ import annotations

import unittest
from datetime import UTC, datetime
from unittest import mock

from sqlalchemy import event, func, select

from action_platform.core.context import PullRequestReview, PullRequestRow, Run
from action_platform.core.rest import Cached
from action_platform.providers.protection.gitlab import GitlabProtection
from tests.test_access import GateCase
from tests.test_import_github import FakeGithub, ImportCase
from tests.test_protection import GitlabHost, HostFiles, patch_host

try:
    from fastapi.testclient import TestClient
except ImportError:
    TestClient = None

AT = datetime(2026, 11, 1, tzinfo=UTC)

PULL = PullRequestRow(
    number=1,
    title="feat: x",
    url="u",
    author="ada",
    head="feature/1-x",
    base="main",
    state="open",
    draft=False,
    created_at=AT,
    updated_at=AT,
    merged_at=None,
    source="gitlab",
)


class Held:
    def __init__(self, pool) -> None:
        self.pool = pool
        self.seen: list[int] = []

    def answer(self, value=None):
        self.seen.append(self.pool.checkedout())

        return value

    def wrap(self, call):
        def asked(*args, **kwargs):
            self.answer()

            return call(*args, **kwargs)

        return asked


class Reviews:
    def __init__(self, held: Held) -> None:
        self.held = held

    def pull_request_review(self, repo, number, author=None):
        return self.held.answer(PullRequestReview(None, None, True))


@unittest.skipUnless(TestClient, "fastapi is not installed")
class ShortTransactionCase(GateCase):
    def setUp(self):
        super().setUp()
        from app.repositories.configuration.config_store import ConfigStore

        self.registry_id = self.register()
        self.db = self.app.state.db
        self.held = Held(self.db.engine.pool)
        self.configs = ConfigStore(self.db)
        self.configs.set(
            self.registry_id, {"source_host": {"kind": "gitlab", "repo": "acme/demo"}}
        )
        self.connect_host()

    def connect_host(self) -> None:
        from app.core.db.models import App, SourceHost

        with self.db.session() as s:
            s.add(
                SourceHost(
                    id="h1",
                    organization_id=self.org["id"],
                    kind="gitlab",
                    name="gitlab",
                    auth_kind="token",
                    token_encrypted=self.app.state.sealer.seal("glpat"),
                )
            )
            s.get(App, "a1").source_host_id = "h1"

    def handlers(self):
        from app.repositories.workspace.source import get_registry
        from app.services.jobs.handlers import JobHandlers

        return JobHandlers(self.db, self.app.state.sealer, get_registry())

    def payload(self, **extra):
        return {
            "organization_id": self.org["id"],
            "app_id": "a1",
            "registry_id": self.registry_id,
            "project_id": "p1",
            "path": "jobs",
            **extra,
        }


class ImportActivityTest(ShortTransactionCase):
    def test_the_host_and_the_ci_server_are_asked_with_no_connection_held(self):
        from app.core.db.models import CiRun, PullRequest
        from app.services.activity.imports import service
        from app.services.ci.service import CiService

        held = self.held
        host = Reviews(held)
        runner = mock.Mock()
        runner.name = "gitlab_ci"
        runner.runs.side_effect = lambda *a: held.answer([Run(3, "success")])

        with (
            mock.patch.object(
                service.ActivityService, "remote_releases", lambda *a: held.answer([])
            ),
            mock.patch.object(
                service.ActivityService,
                "remote_pull_requests",
                lambda *a: held.answer([PULL]),
            ),
            mock.patch.object(
                service.ActivityService, "source_for", staticmethod(lambda *a: host)
            ),
            mock.patch.object(CiService, "runner_for", lambda *a: runner),
            mock.patch(
                "app.services.deployments.records.at_destination",
                lambda *a: held.answer({}),
            ),
        ):
            errors = self.handlers().import_activity(self.payload())

        self.assertEqual(errors["pull_requests"], None, errors)
        self.assertEqual(errors["ci"], None, errors)
        self.assertEqual(held.seen, [0, 0, 0, 0, 0])

        with self.db.session() as s:
            self.assertTrue(
                s.scalars(select(PullRequest).where(PullRequest.app_id == "a1"))
                .one()
                .approved
            )
            self.assertEqual(
                s.scalar(
                    select(func.count()).select_from(CiRun).where(CiRun.app_id == "a1")
                ),
                1,
            )


class ProtectionJobTest(ShortTransactionCase):
    def setUp(self):
        super().setUp()
        self.gitlab = GitlabHost()
        send = self.held.wrap(self.gitlab.host)
        patcher = mock.patch(
            "app.services.protection.service.build_branch_protection",
            side_effect=lambda kind, repo, token, **_: GitlabProtection(
                repo, token, send=send
            ),
        )
        patcher.start()
        self.addCleanup(patcher.stop)
        patch_host(self, HostFiles())
        self.configs.set(
            self.registry_id,
            {
                **self.configs.get(self.registry_id),
                "gitflow": {"protection": {"enforce": True}},
            },
        )

    def test_apply_and_reconcile_ask_the_host_with_no_connection_held(self):
        from app.repositories.protection import ProtectionStore

        handlers = self.handlers()
        handlers.protection(self.payload(body={"action": "apply"}))
        handlers.protection(self.payload(body={"action": "reconcile"}))

        self.assertTrue(self.held.seen)
        self.assertEqual(set(self.held.seen), {0})

        with self.db.session() as s:
            self.assertIsNotNone(ProtectionStore(s).of("a1").applied_at)


class RemovalJobTest(ShortTransactionCase):
    def removing(self):
        from app.services.projects.apps import AppService

        return (
            mock.patch(
                "app.services.jobs.handlers.DeploymentsService.destroy",
                self.held.wrap(lambda *a: None),
            ),
            mock.patch.object(
                AppService,
                "delete_repository",
                lambda _, id, creds: self.held.answer("acme/demo"),
            ),
        )

    def test_an_app_and_its_repository_go_with_no_connection_held(self):
        from app.core.db.models import App

        stacks, repository = self.removing()

        with stacks, repository:
            result = self.handlers().destroy(self.payload(body={"repository": True}))

        self.assertEqual(result["repositories"], ["acme/demo"])
        self.assertEqual(self.held.seen, [0, 0])

        with self.db.session() as s:
            self.assertIsNone(s.get(App, "a1"))

    def test_a_project_and_its_repositories_go_with_no_connection_held(self):
        from app.core.db.models import Project

        stacks, repository = self.removing()

        with stacks, repository:
            result = self.handlers().destroy_project(
                self.payload(body={"repository": True})
            )

        self.assertEqual(result["repositories"], ["acme/demo"])
        self.assertEqual(self.held.seen, [0, 0])

        with self.db.session() as s:
            self.assertIsNone(s.get(Project, "p1"))


class ResponseStoreTest(ShortTransactionCase):
    def test_answers_are_kept_in_memory_and_written_once_the_work_is_done(self):
        from app.core.db.models import HostResponse
        from app.repositories.integrations.host_budget import ResponseStore

        store = ResponseStore(self.db, "a1")
        checkouts: list[object] = []
        pool = self.db.engine.pool

        def counted(*_):
            checkouts.append(1)

        event.listen(pool, "checkout", counted)

        try:
            store.store("https://host/x", Cached('"e"', None, {"a": 1}))
            self.assertEqual(store.load("https://host/x").body, {"a": 1})
        finally:
            event.remove(pool, "checkout", counted)

        self.assertEqual(checkouts, [])

        store.flush()

        with self.db.session() as s:
            self.assertEqual(
                s.scalar(select(func.count()).select_from(HostResponse)), 1
            )

        self.assertEqual(
            ResponseStore(self.db, "a1").load("https://host/x").etag, '"e"'
        )


class ImportOrganizationTest(ImportCase):
    def test_the_host_is_asked_with_no_connection_held(self):
        from app.services.jobs.worker import Worker

        held = Held(self.app.state.db.engine.pool)

        for name in ("repositories", "projects", "teams", "people"):
            self.patch(FakeGithub, name, held.wrap(getattr(FakeGithub, name)))

        queued = self.client.post(
            "/api/v1/import/github",
            json={
                "host_id": "gh",
                "organization": "acme",
                "repositories": ["acme/web"],
                "teams": ["platform"],
                "people": ["ana", "bob"],
                "role": "developer",
            },
            headers=self.h(),
        )
        self.assertEqual(queued.status_code, 202, queued.text)

        worker = Worker(self.app.state.db, self.app.state.secrets, "test")
        self.assertEqual(worker.run(once=True), 1)

        done = self.client.get(
            f"/api/v1/jobs/{queued.json()['job']}", headers=self.h()
        ).json()
        self.assertEqual(done["status"], "done", done)
        self.assertEqual(done["result"]["projects"], ["web"])
        self.assertEqual(held.seen, [0, 0, 0])
