"""`/api/v1/projects/{project}/apps/{app}/view` and `/api/v1/projects/{project}`: one call per app screen, one row per project."""

from __future__ import annotations

import unittest
from unittest import mock

from tests.test_access import GateCase

try:
    from fastapi.testclient import TestClient
except ImportError:
    TestClient = None

VIEW = "/api/v1/projects/p1/apps/a1/view"


@unittest.skipUnless(TestClient, "fastapi is not installed")
class AppViewTest(GateCase):
    def setUp(self):
        super().setUp()
        self.registry_id = self.register()

    def add_host(self) -> None:
        from app.core.auth.crypto import Sealer
        from app.core.db.models import SourceHost

        with self.app.state.db.session() as s:
            s.add(
                SourceHost(
                    id="h1",
                    organization_id=self.org["id"],
                    kind="github",
                    name="GitHub",
                    token_encrypted=Sealer(self.app.state.secrets).seal("t"),
                )
            )

    def test_answers_what_the_single_endpoints_answer(self):
        self.add_host()
        base = f"/api/v1/apps/{self.registry_id}"
        res = self.client.get(VIEW, params={"commits": 2}, headers=self.h())
        self.assertEqual(res.status_code, 200, res.text)
        view = res.json()

        def one(path: str, **params):
            return self.client.get(base + path, params=params, headers=self.h()).json()

        self.assertEqual(view["detail"], one(""))
        self.assertEqual(view["gitflow"], one("/gitflow"))
        self.assertEqual(view["commits"], one("/commits", limit=2))
        self.assertEqual(view["branches"], one("/branches"))
        self.assertEqual(view["tags"], one("/tags"))
        self.assertEqual(view["releases"], one("/releases"))
        self.assertEqual(view["manifest"], one("/manifest"))
        self.assertEqual(view["changes"], one("/changes"))
        self.assertEqual([h["id"] for h in view["hosts"]], ["h1"])
        self.assertEqual(
            view["rules"],
            self.client.get("/api/v1/gitflow/rules", headers=self.h()).json(),
        )

    def test_reads_the_snapshot_once(self):
        from app.repositories.workspace.snapshots import SnapshotStore

        self.client.get(VIEW, headers=self.h())
        get = SnapshotStore.get

        with mock.patch.object(
            SnapshotStore, "get", autospec=True, side_effect=get
        ) as spy:
            res = self.client.get(VIEW, headers=self.h())

        self.assertEqual(res.status_code, 200, res.text)
        self.assertEqual(spy.call_count, 1)

    def test_takes_the_first_snapshot_with_the_app_credentials(self):
        from action_platform.core.flow.local import git as git_module
        from action_platform.core.flow.local.repository import Repository
        from app.repositories.workspace.snapshots import SnapshotStore
        from app.schemas.common import SourceCredentials
        from app.services.workspace import git_auth

        SnapshotStore(self.app.state.db).delete(self.registry_id)
        seen: list[dict] = []
        clone = Repository.clone

        def spy(url, path, **kwargs):
            seen.append(dict(git_module.AUTH_ENV.get() or {}))
            return clone(url, path, **kwargs)

        git_auth.use_resolver(lambda _: SourceCredentials(kind="github", token="t0k3n"))
        self.addCleanup(git_auth.use_resolver, None)

        with mock.patch.object(Repository, "clone", side_effect=spy):
            res = self.client.get(VIEW, headers=self.h())

        self.assertEqual(res.status_code, 200, res.text)
        self.assertTrue(seen)
        self.assertTrue(all(env.get("AP_GIT_TOKEN") == "t0k3n" for env in seen))

    def test_an_app_outside_the_project_is_not_found(self):
        res = self.client.get("/api/v1/projects/p1/apps/nope/view", headers=self.h())

        self.assertEqual(res.status_code, 404)

    def test_one_project_row(self):
        res = self.client.get("/api/v1/projects/p1", headers=self.h())
        self.assertEqual(res.status_code, 200, res.text)
        row = res.json()
        listed = self.client.get("/api/v1/projects", headers=self.h()).json()

        self.assertEqual(row, next(p for p in listed if p["id"] == "p1"))
        self.assertEqual([a["id"] for a in row["apps"]], ["a1"])

    def test_an_unknown_project_is_not_found(self):
        res = self.client.get("/api/v1/projects/nope", headers=self.h())

        self.assertEqual(res.status_code, 404)
