"""`/api/v1`: the gate in front of the API — who the caller is, what their role, scope and reach allow, what gets filled in."""

from __future__ import annotations

import unittest

from action_platform.testing.fixtures import TempCase, git
from app.repositories.base import DirectoryError
from app.services.briefs import MIN_CLIENT_VERSION
from tests.support import (
    migrated_url,
    plug_ci_server,
    plug_plugins_index,
    register_app,
    seeded_repo,
)

try:
    from fastapi.testclient import TestClient
except ImportError:
    TestClient = None


@unittest.skipUnless(TestClient, "fastapi is not installed")
class GateCase(TempCase):
    def setUp(self):
        super().setUp()
        from app.api.app import build

        plug_ci_server(self)
        plug_plugins_index(self)

        self.setenv("AP_HOME", str(self.tmp_path / "home"))
        self.setenv(
            "AP_WORKSPACES",
            str(self.tmp_path / "home" / "action-platform" / "workspaces"),
        )
        self.setenv("AP_WORKSPACE_TTL", "0")
        self.setenv("AP_ALLOW_UNAUTHENTICATED", "0")
        self.setenv("AP_ALLOW_FILE_URLS", "1")
        self.app = build(
            token="shared",
            database_url=migrated_url(self.tmp_path / "gate.db"),
            auth_secret="s3cret",
            public_url="https://ap.example.com",
        )
        self.client = TestClient(self.app)
        self.repo = seeded_repo(self.tmp_path)
        git(self.repo, "checkout", "-q", "main")
        self.url = self.repo.as_uri()
        from app.core.auth.secrets import Secrets

        signed = self.client.post(
            "/api/auth/sign-up",
            json={
                "name": "Ana",
                "email": "ana@example.com",
                "password": "password1",
                "setup_token": Secrets("s3cret").setup_token(),
            },
        ).json()
        self.session = signed["session"]["token"]
        self.user_id = signed["user"]["id"]
        self.org = self.client.post(
            "/api/auth/organizations",
            json={"name": "Acme", "slug": "acme"},
            headers=self.h(),
        ).json()

    def h(self, token: str | None = None) -> dict:
        return {"Authorization": f"Bearer {token or self.session}"}

    def register(self) -> str:
        from app.core.db.models import App, Project

        registry_id = register_app(self.app, self.url)
        with self.app.state.db.session() as s:
            s.add(
                Project(id="p1", organization_id=self.org["id"], name="Web", slug="web")
            )
            s.add(App(id="a1", project_id="p1", registry_id=registry_id, name="demo"))
        return registry_id

    def scopes(self, *names: str, criticality: str = "high") -> None:
        from app.core.db.models import Scope

        with self.app.state.db.session() as s:
            for name in names:
                s.add(
                    Scope(
                        id=f"scope-{name}",
                        app_id="a1",
                        name=name,
                        kind="web",
                        criticality="test" if name == "dev" else criticality,
                    )
                )

    def team_role(self, role: str, project_id: str = "p1") -> str:
        """Ana as a member whose only access is `role` in a team owning `project_id`."""
        from app.core.db.models import Member, Project, Team, TeamMember

        with self.app.state.db.session() as s:
            s.query(Member).update({"role": "member"})
            team = s.get(Team, "t-" + role)

            if team is None:
                s.add(
                    Team(
                        id="t-" + role,
                        organization_id=self.org["id"],
                        name=role,
                        slug=role,
                    )
                )
                s.add(
                    TeamMember(
                        id="tm-" + role,
                        team_id="t-" + role,
                        user_id=self.user_id,
                        role=role,
                    )
                )
                s.flush()

            project = s.get(Project, project_id)

            if project is not None:
                project.team_id = "t-" + role

        return "t-" + role

    def token(self, scope: str) -> str:
        res = self.client.post(
            "/api/v1/tokens", json={"scope": scope, "name": "t"}, headers=self.h()
        )
        assert res.status_code == 201, res.text
        return res.json()["token"]


class IdentityTest(GateCase):
    def test_the_organization_header_picks_the_organization(self):
        other = self.client.post(
            "/api/auth/organizations",
            json={"name": "Beta", "slug": "beta"},
            headers=self.h(),
        ).json()
        self.client.post(
            "/api/v1/teams",
            json={"name": "Core"},
            headers={**self.h(), "X-Organization": self.org["id"]},
        )

        me = self.client.get(
            "/api/v1/me", headers={**self.h(), "X-Organization": other["id"]}
        ).json()
        by_header = self.client.get(
            "/api/v1/teams", headers={**self.h(), "X-Organization": other["id"]}
        ).json()
        by_query = self.client.get(
            f"/api/v1/teams?organization={self.org['id']}", headers=self.h()
        ).json()

        self.assertEqual(me["organization"]["id"], other["id"])
        self.assertEqual(by_header, [])
        self.assertEqual([t["name"] for t in by_query], ["Core"])

    def test_unauthenticated_and_shared_secret_do_not_pass(self):
        self.assertEqual(self.client.get("/api/v1/me").status_code, 401)
        self.assertEqual(
            self.client.get(
                "/api/v1/me", headers={"authorization": "Bearer shared"}
            ).status_code,
            401,
        )

    def test_me_by_session_cookie_and_by_token(self):
        me = self.client.get("/api/v1/me", headers=self.h()).json()
        self.assertEqual(
            (me["organization"]["slug"], me["role"], me["role_label"]),
            ("acme", "owner", "Owner"),
        )
        self.assertTrue(me["permissions"]["org.manage"])
        self.assertEqual(me["min_client_version"], MIN_CLIENT_VERSION)
        signed = self.client.get(
            "/api/auth/session", headers={"X-Session-Token": self.session}
        ).json()
        by_cookie = self.client.get(
            "/api/v1/me",
            headers={
                "cookie": f"better-auth.session_token={signed['session']['cookie']}"
            },
        )
        self.assertEqual(by_cookie.status_code, 200, by_cookie.text)
        raw = self.token("read write")
        via = self.client.get(
            "/api/v1/me",
            headers={**self.h(raw), "X-Action-Platform-Client": "Claude Code/1"},
        ).json()
        self.assertEqual(via["scope"], ["read", "write"])
        self.assertFalse(via["permissions"]["app.release"])
        tokens = self.client.get(
            "/api/auth/tokens", headers={"X-Session-Token": self.session}
        ).json()
        self.assertEqual(tokens[0]["clients"][0]["name"], "Claude Code/1")

    def test_organizations_and_directory(self):
        orgs = self.client.get("/api/v1/organizations", headers=self.h()).json()
        self.assertEqual(
            orgs[0]["grantable_scopes"], ["read", "write", "release", "admin"]
        )
        created = self.client.post(
            "/api/v1/projects", json={"name": "Web"}, headers=self.h()
        )
        self.assertEqual(created.status_code, 201, created.text)
        team = self.client.post(
            "/api/v1/teams", json={"name": "Core"}, headers=self.h()
        ).json()
        self.assertEqual(
            self.client.post(
                "/api/v1/teams/members",
                json={"team_id": team["id"], "user_id": self.user_id},
                headers=self.h(),
            ).status_code,
            201,
        )
        self.assertEqual(
            self.client.post(
                "/api/v1/projects/team",
                json={"project_id": created.json()["id"], "team_id": team["id"]},
                headers=self.h(),
            ).status_code,
            200,
        )
        projects = self.client.get("/api/v1/projects", headers=self.h()).json()
        self.assertEqual(projects[0]["team"]["name"], "Core")
        self.assertEqual(
            self.client.put(
                f"/api/v1/projects/{created.json()['id']}/team",
                json={"team_id": None},
                headers=self.h(),
            ).status_code,
            200,
        )
        projects = self.client.get("/api/v1/projects", headers=self.h()).json()
        self.assertIsNone(projects[0]["team"])
        teams = self.client.get("/api/v1/teams", headers=self.h()).json()
        self.assertEqual(teams[0]["members"][0]["email"], "ana@example.com")
        members = self.client.get("/api/v1/members", headers=self.h()).json()
        self.assertEqual(members[0]["role_label"], "Owner")
        last_owner = self.client.post(
            "/api/v1/members/role",
            json={"user_id": self.user_id, "role": "viewer"},
            headers=self.h(),
        )
        self.assertEqual(last_owner.status_code, 400)

    def test_management_needs_role_and_scope(self):
        raw = self.token("read write")
        refused = self.client.post(
            "/api/v1/projects", json={"name": "X"}, headers=self.h(raw)
        )
        self.assertEqual(refused.status_code, 403)
        self.assertIn("scope", refused.json()["detail"])


class AppsTest(GateCase):
    def test_apps_are_filtered_to_the_organization_and_reach(self):
        registry_id = self.register()
        listed = self.client.get("/api/v1/apps", headers=self.h()).json()
        self.assertEqual([a["id"] for a in listed], [registry_id])
        self.assertEqual(
            self.client.get(
                f"/api/v1/apps/{registry_id}", headers=self.h()
            ).status_code,
            200,
        )
        self.assertEqual(
            self.client.get("/api/v1/apps/nope", headers=self.h()).status_code, 404
        )
        narrow = self.token(f"read org:{self.org['id']} project:p1 app:a1")
        self.assertEqual(
            len(self.client.get("/api/v1/apps", headers=self.h(narrow)).json()), 1
        )
        self.assertEqual(
            self.client.post(
                "/api/v1/apps", json={"url": self.url}, headers=self.h(narrow)
            ).status_code,
            403,
        )

    def test_unexposed_and_forbidden_routes(self):
        registry_id = self.register()
        self.assertEqual(
            self.client.delete(
                f"/api/v1/apps/{registry_id}/nope", headers=self.h()
            ).status_code,
            404,
        )

        self.team_role("viewer")
        refused = self.client.post(
            f"/api/v1/apps/{registry_id}/sync", json={}, headers=self.h()
        )
        self.assertEqual(refused.status_code, 403)
        self.assertIn("viewer", refused.json()["detail"])

    def test_credentials_and_identity_are_filled_in(self):
        from app.core.db.models import OrganizationSetting

        registry_id = self.register()
        with self.app.state.db.session() as s:
            s.add(
                OrganizationSetting(
                    organization_id=self.org["id"],
                    git_author_name="Bot",
                    git_author_email="bot@acme.io",
                )
            )
        from app.services.projects.apps import AppService

        seen = {}
        original = AppService.sync

        def spy(service, id, credentials=None, reset=False, **kwargs):
            seen["credentials"] = credentials.model_dump() if credentials else None
            return original(service, id, credentials, reset=reset, **kwargs)

        self.patch(AppService, "sync", spy)
        res = self.client.post(
            f"/api/v1/apps/{registry_id}/sync", json={}, headers=self.h()
        )
        self.assertEqual(res.status_code, 202, res.text)

        from app.services.jobs.worker import Worker

        Worker(self.app.state.db, self.app.state.secrets, "test").run(once=True)
        self.assertEqual(
            (seen["credentials"]["author_name"], seen["credentials"]["author_email"]),
            ("Bot", "bot@acme.io"),
        )
        listed = self.client.get("/api/v1/projects", headers=self.h()).json()
        self.assertIsNotNone(listed[0]["apps"][0]["last_synced_at"])

    def test_get_routes_clone_with_the_organizations_credentials(self):
        from action_platform.core.flow.local import git as core_git
        from action_platform.core.flow.local.repository import Repository
        from app.core.db.models import App, OrganizationSetting, SourceHost

        registry_id = self.register()
        with self.app.state.db.session() as s:
            s.add(
                OrganizationSetting(
                    organization_id=self.org["id"],
                    git_author_name="Bot",
                    git_author_email="bot@acme.io",
                )
            )
            s.add(
                SourceHost(
                    id="h1",
                    organization_id=self.org["id"],
                    kind="github",
                    name="GitHub",
                    auth_kind="token",
                    token_encrypted=self.app.state.sealer.seal("ghp_secret"),
                )
            )
            s.get(App, "a1").source_host_id = "h1"

        seen = {}
        original = Repository.clone

        def spy(url, path, *args, **kwargs):
            seen["env"] = dict(core_git.AUTH_ENV.get() or {})
            return original(url, path, *args, **kwargs)

        self.patch(Repository, "clone", staticmethod(spy))
        from app.repositories.workspace.snapshots import SnapshotStore

        SnapshotStore(self.app.state.db).delete(registry_id)

        res = self.client.get(f"/api/v1/apps/{registry_id}", headers=self.h())

        self.assertEqual(res.status_code, 200, res.text)
        self.assertEqual(seen["env"]["AP_GIT_TOKEN"], "ghp_secret")
        self.assertEqual(seen["env"]["AP_GIT_USER"], "x-access-token")
        self.assertEqual(seen["env"]["GIT_AUTHOR_NAME"], "Bot")

    def test_an_app_whose_host_was_removed_takes_the_reconnected_host(self):
        from app.core.db.models import App, RegistryEntry, SourceHost
        from app.services.integrations.hosts.directory import IntegrationsDirectory

        registry_id = self.register()
        sealer = self.app.state.sealer

        with self.app.state.db.session() as s:
            s.add(
                SourceHost(
                    id="h2",
                    organization_id=self.org["id"],
                    kind="github",
                    name="GitHub",
                    auth_kind="oauth",
                    token_encrypted=sealer.seal("gho_new"),
                )
            )
            s.get(RegistryEntry, registry_id).url = "https://github.com/acme/app"
            s.get(App, "a1").source_host_id = "removed"

        with self.app.state.db.session() as s:
            directory = IntegrationsDirectory(s, sealer)
            app = s.get(App, "a1")
            host_id = directory.relink_app_host(self.org["id"], app)
            creds = directory.for_app(self.org["id"], app)

        with self.app.state.db.session() as s:
            linked = s.get(App, "a1").source_host_id

        self.assertEqual((host_id, creds.token, linked), ("h2", "gho_new", "h2"))

    def test_source_host_token_is_decrypted_from_the_web_apps_ciphertext(self):
        from app.core.auth.crypto import Sealer
        from app.core.db.models import SourceHost
        from app.services.integrations.hosts.directory import IntegrationsDirectory

        sealer = Sealer(self.app.state.secrets)
        with self.app.state.db.session() as s:
            s.add(
                SourceHost(
                    id="h1",
                    organization_id=self.org["id"],
                    kind="github",
                    name="GitHub",
                    token_encrypted=sealer.seal("ghp_x"),
                    default_owner="acme",
                    auth_kind="token",
                )
            )
        with self.app.state.db.session() as s:
            creds = IntegrationsDirectory(s, sealer).credentials_for(
                self.org["id"], "h1"
            )
        self.assertEqual(
            (creds.kind, creds.token, creds.owner), ("github", "ghp_x", "acme")
        )
        with self.app.state.db.session() as s:
            self.assertEqual(
                IntegrationsDirectory(s, sealer).host_id_for_url(
                    self.org["id"], "https://github.com/acme/x.git"
                ),
                "h1",
            )

    def test_a_url_off_the_hosts_origin_gets_no_host(self):
        from app.core.auth.crypto import Sealer
        from app.core.db.models import SourceHost
        from app.services.integrations.hosts.directory import IntegrationsDirectory

        sealer = Sealer(self.app.state.secrets)
        with self.app.state.db.session() as s:
            for id, kind, base_url in (
                ("h1", "github", None),
                ("h2", "gitlab", "https://git.example.com:8443"),
            ):
                s.add(
                    SourceHost(
                        id=id,
                        organization_id=self.org["id"],
                        kind=kind,
                        name=id,
                        base_url=base_url,
                        token_encrypted=sealer.seal("t"),
                        auth_kind="token",
                    )
                )
        with self.app.state.db.session() as s:
            directory = IntegrationsDirectory(s, sealer)
            found = {
                url: directory.host_id_for_url(self.org["id"], url)
                for url in (
                    "https://github.com/acme/x.git",
                    "https://github.com.evil.example.com/acme/x.git",
                    "https://github.com@evil.example.com/acme/x.git",
                    "http://github.com/acme/x.git",
                    "https://gitlab.evil.example.com/acme/x.git",
                    "https://git.example.com:8443/acme/x.git",
                    "https://git.example.com/acme/x.git",
                    "git@github.com:acme/x.git",
                )
            }

        self.assertEqual(
            found,
            {
                "https://github.com/acme/x.git": "h1",
                "https://github.com.evil.example.com/acme/x.git": None,
                "https://github.com@evil.example.com/acme/x.git": None,
                "http://github.com/acme/x.git": None,
                "https://gitlab.evil.example.com/acme/x.git": None,
                "https://git.example.com:8443/acme/x.git": "h2",
                "https://git.example.com/acme/x.git": None,
                "git@github.com:acme/x.git": None,
            },
        )


class MatrixTest(GateCase):
    def test_matrix_carries_the_organizations_template_sources(self):
        from app.core.db.models import TemplateSource

        with self.app.state.db.session() as s:
            s.add(
                TemplateSource(
                    id="t1",
                    organization_id=self.org["id"],
                    name="mine",
                    url="https://example.com/x.git",
                    ref="v1",
                )
            )
        with self.app.state.db.session() as s:
            from app.services.integrations.hosts.directory import IntegrationsDirectory

            specs = IntegrationsDirectory(s).source_specs_of(self.org["id"])
        self.assertEqual(
            specs,
            [
                {
                    "name": "mine",
                    "url": "https://example.com/x.git",
                    "ref": "v1",
                    "credentials": None,
                    "organization_id": self.org["id"],
                }
            ],
        )
        with self.assertRaises(DirectoryError), self.app.state.db.session() as s:
            IntegrationsDirectory(s).source_spec_by_name(self.org["id"], "other")

    def test_a_plugins_slug_names_the_official_catalog(self):
        from pathlib import Path
        from unittest import mock

        from action_platform.core import extensions
        from app.services.integrations.hosts.directory import IntegrationsDirectory

        with (
            mock.patch.object(
                extensions.current(), "overlay_roots", lambda: [("dokploy", Path("."))]
            ),
            self.app.state.db.session() as s,
        ):
            directory = IntegrationsDirectory(s)
            self.assertIsNone(directory.source_spec_by_name(self.org["id"], "dokploy"))
            self.assertIsNone(directory.source_spec_by_name(self.org["id"], "official"))

            with self.assertRaises(DirectoryError):
                directory.source_spec_by_name(self.org["id"], "other")


class CatalogAndPreviewTest(GateCase):
    def test_access_catalog(self):
        rows = self.client.get("/api/v1/access", headers=self.h()).json()
        self.assertEqual([r["id"] for r in rows["roles"]], ["owner", "admin", "member"])
        self.assertEqual(
            [r["id"] for r in rows["team_roles"]],
            ["maintainer", "deployer", "developer", "viewer"],
        )
        self.assertEqual(rows["roles"][2]["grantable_scopes"], ["read"])
        self.assertEqual(rows["team_roles"][2]["grantable_scopes"], ["read", "write"])
        self.assertEqual(rows["default_scopes"], ["read", "write", "release", "admin"])
        self.assertIn("app.release", [p["id"] for p in rows["permissions"]])

    def test_next_version_preview(self):
        registry_id = self.register()
        res = self.client.get(
            f"/api/v1/apps/{registry_id}/next-version",
            params={"level": "minor"},
            headers=self.h(),
        )
        self.assertEqual(res.status_code, 200, res.text)
        body = res.json()
        self.assertEqual(
            (body["current"], body["next"], body["prerelease"]),
            ("1.2.3", "1.3.0", False),
        )
        rc = self.client.get(
            f"/api/v1/apps/{registry_id}/next-version",
            params={"level": "patch", "branch": "feature/1"},
            headers=self.h(),
        ).json()
        self.assertEqual((rc["next"], rc["prerelease"]), ("1.2.4-rc.1", True))

    def test_branch_plan(self):
        registry_id = self.register()
        res = self.client.get(
            f"/api/v1/apps/{registry_id}/branches/plan",
            params={"kind": "feature", "code": "42", "slug": "Login Page"},
            headers=self.h(),
        )
        self.assertEqual(res.status_code, 200, res.text)
        self.assertEqual(
            (res.json()["branch"], res.json()["base"]),
            ("feature/42-login-page", "main"),
        )
        hotfix = self.client.get(
            f"/api/v1/apps/{registry_id}/branches/plan",
            params={"kind": "hotfix", "code": "7"},
            headers=self.h(),
        ).json()
        self.assertEqual(hotfix["base"], "main")


class AppUnderProjectTest(GateCase):
    def test_workspace_routes_answer_under_the_project(self):
        registry_id = self.register()

        nested = self.client.get("/api/v1/projects/p1/apps/a1", headers=self.h())
        by_registry = self.client.get(
            f"/api/v1/projects/p1/apps/{registry_id}/gitflow", headers=self.h()
        )
        legacy = self.client.get(f"/api/v1/apps/{registry_id}", headers=self.h())

        self.assertEqual(nested.status_code, 200, nested.text)
        self.assertEqual(nested.json()["id"], registry_id)
        self.assertNotIn("deprecation", nested.headers)
        self.assertEqual(by_registry.status_code, 200, by_registry.text)
        self.assertEqual(legacy.status_code, 200, legacy.text)
        self.assertEqual(legacy.headers["deprecation"], "true")
        self.assertEqual(
            self.client.get(
                f"/api/apps/{registry_id}", headers={"authorization": "Bearer shared"}
            ).status_code,
            401,
        )

    def test_a_sync_under_the_project_is_queued(self):
        registry_id = self.register()

        nested = self.client.post(
            "/api/v1/projects/p1/apps/a1/sync", json={}, headers=self.h()
        )
        legacy = self.client.post(
            f"/api/v1/apps/{registry_id}/sync", json={}, headers=self.h()
        )

        self.assertEqual(nested.status_code, 202, nested.text)
        self.assertNotIn("deprecation", nested.headers)
        self.assertEqual(legacy.headers["deprecation"], "true")

    def test_the_project_lists_its_own_apps(self):
        registry_id = self.register()

        mine = self.client.get("/api/v1/projects/p1/apps", headers=self.h())
        other = self.client.get("/api/v1/projects/p2/apps", headers=self.h())

        every = self.client.get("/api/v1/projects/-/apps", headers=self.h())

        self.assertEqual([r["id"] for r in mine.json()], [registry_id])
        self.assertEqual([r["id"] for r in every.json()], [registry_id])
        self.assertNotIn("deprecation", mine.headers)
        self.assertEqual(other.status_code, 404)

    def test_a_dash_stands_for_the_project_of_the_registry_id(self):
        registry_id = self.register()

        found = self.client.get(
            f"/api/v1/projects/-/apps/{registry_id}/tags", headers=self.h()
        )

        self.assertEqual(found.status_code, 200, found.text)
        self.assertNotIn("deprecation", found.headers)

    def test_a_dash_also_takes_the_platform_app_id(self):
        registry_id = self.register()

        found = self.client.get("/api/v1/projects/-/apps/a1/tags", headers=self.h())
        synced = self.client.post(
            "/api/v1/projects/-/apps/a1/sync", json={}, headers=self.h()
        )

        self.assertEqual(found.status_code, 200, found.text)
        self.assertEqual(synced.status_code, 202, synced.text)
        self.assertIn(registry_id, self.jobs_of_registry())

    def jobs_of_registry(self) -> list[str]:
        import json

        from app.core.db.models import Job

        with self.app.state.db.session() as s:
            return [json.loads(j.payload).get("registry_id") for j in s.query(Job)]

    def test_an_app_of_another_project_is_not_found(self):
        self.register()

        self.assertEqual(
            self.client.get(
                "/api/v1/projects/p2/apps/a1/gitflow", headers=self.h()
            ).status_code,
            404,
        )

    def test_the_project_routes_keep_their_own_handlers(self):
        self.register()

        releases = self.client.get(
            "/api/v1/projects/p1/apps/a1/releases", headers=self.h()
        )

        versions = self.client.get(
            "/api/v1/projects/p1/apps/a1/versions", headers=self.h()
        )

        self.assertEqual(releases.status_code, 200, releases.text)
        self.assertIn("items", releases.json())
        self.assertEqual(versions.status_code, 200, versions.text)
        self.assertIsInstance(versions.json(), list)

    def test_the_schema_lists_each_app_route_under_its_project(self):
        paths = self.client.get("/openapi.json").json()["paths"]
        nested = "/api/v1/projects/{project_id}/apps/{app_id}"

        self.assertTrue(paths["/api/apps/{id}/gitflow"]["get"]["deprecated"])
        self.assertNotIn("deprecated", paths[nested + "/gitflow"]["get"])
        self.assertEqual(
            [p["name"] for p in paths[nested + "/commits"]["get"]["parameters"]][:2],
            ["project_id", "app_id"],
        )
        self.assertEqual(set(paths[nested]), {"get", "delete"})


class OrganizationFromProjectTest(GateCase):
    def setUp(self):
        super().setUp()
        self.register()
        self.client.post(
            "/api/auth/organizations",
            json={"name": "Beta", "slug": "beta"},
            headers=self.h(),
        )
        self.every = self.token("read write org:*")

    def test_a_token_for_every_organization_reaches_an_app_route_without_the_header(
        self,
    ):
        res = self.client.get(
            "/api/v1/projects/p1/apps/a1/deployments", headers=self.h(self.every)
        )

        self.assertEqual(res.status_code, 200, res.text)

    def test_a_project_no_organization_of_the_caller_has_stays_unknown(self):
        res = self.client.get(
            "/api/v1/projects/nope/apps/a1/deployments", headers=self.h(self.every)
        )

        self.assertEqual(res.status_code, 400)
        self.assertIn("X-Organization", res.text)

    def test_an_organization_route_still_needs_the_header(self):
        res = self.client.get("/api/v1/teams", headers=self.h(self.every))

        self.assertEqual(res.status_code, 400)

    def sync(self, app: str, project: str, headers: dict):
        return self.client.post(
            f"/api/v1/projects/{project}/apps/{app}/sync-develop",
            json={"dry_run": True},
            headers=headers,
        )

    def test_a_dash_project_reaches_a_project_route_for_every_organization(self):
        real = self.sync("a1", "p1", self.h(self.every))
        dash = self.sync("a1", "-", self.h(self.every))

        self.assertEqual(dash.status_code, real.status_code, dash.text)
        self.assertNotIn("X-Organization", dash.text)
        self.assertNotIn("project not found", dash.text)

    def test_a_dash_project_reaches_a_project_route_for_a_normal_token(self):
        token = self.token(f"read write release org:{self.org['id']}")

        real = self.sync("a1", "p1", self.h(token))
        dash = self.sync("a1", "-", self.h(token))

        self.assertEqual(dash.status_code, real.status_code, dash.text)
        self.assertNotIn("project not found", dash.text)

    def test_a_dash_project_with_an_unknown_app_stays_unknown(self):
        dash = self.sync("nope", "-", self.h(self.every))

        self.assertEqual(dash.status_code, 400)
        self.assertIn("X-Organization", dash.text)

    def test_a_dash_project_does_not_reach_an_app_of_another_organization(self):
        from app.core.db.models import App, Organization, Project

        with self.app.state.db.session() as s:
            s.add(Organization(id="foreign", name="Gamma", slug="gamma"))
            s.add(Project(id="px", organization_id="foreign", name="X", slug="x"))
            s.add(App(id="ax", project_id="px", registry_id="rx", name="other"))

        dash = self.sync("ax", "-", self.h(self.every))

        self.assertEqual(dash.status_code, 400)
        self.assertIn("X-Organization", dash.text)


class LegacyAppsNeedACallerTest(GateCase):
    ROLES = ("owner", "admin", "maintainer", "deployer", "developer", "viewer")

    def seat(self, role: str) -> None:
        from app.core.db.models import Member

        if role in ("owner", "admin"):
            with self.app.state.db.session() as s:
                s.query(Member).update({"role": role})
        else:
            self.team_role(role)

    def without_team(self) -> None:
        from app.core.db.models import Member, TeamMember

        with self.app.state.db.session() as s:
            s.query(Member).update({"role": "member"})
            s.query(TeamMember).filter_by(user_id=self.user_id).delete()

    def direct(self, registry_id: str, headers: dict) -> list[int]:
        return [
            self.client.get(f"/api/apps/{registry_id}", headers=headers).status_code,
            self.client.get(
                f"/api/apps/{registry_id}/releases", headers=headers
            ).status_code,
            self.client.post(
                f"/api/apps/{registry_id}/deploy",
                json={"stage": "dev", "dry_run": False},
                headers=headers,
            ).status_code,
            self.client.request(
                "DELETE", f"/api/apps/{registry_id}", headers=headers
            ).status_code,
        ]

    def test_no_role_reaches_an_app_with_the_shared_token_or_off_the_gate(self):
        registry_id = self.register()
        shared = {"authorization": "Bearer shared"}

        for role in (*self.ROLES, "member without team"):
            with self.subTest(role=role):
                if role == "member without team":
                    self.without_team()
                else:
                    self.seat(role)

                self.assertEqual(self.direct(registry_id, shared), [401] * 4)
                self.assertEqual(self.direct(registry_id, self.h()), [401] * 4)

        self.assertEqual(
            [
                self.client.get("/api/apps", headers=shared).status_code,
                self.client.post(
                    "/api/apps", json={"url": self.url}, headers=shared
                ).status_code,
            ],
            [401, 401],
        )

    def test_through_the_gate_each_role_gets_what_the_model_gives(self):
        registry_id = self.register()

        for role in self.ROLES:
            with self.subTest(role=role):
                self.seat(role)
                res = self.client.get(
                    f"/api/v1/projects/p1/apps/{registry_id}", headers=self.h()
                )

                self.assertEqual(res.status_code, 200, res.text)

        self.without_team()

        self.assertEqual(
            self.client.get(
                f"/api/v1/projects/p1/apps/{registry_id}", headers=self.h()
            ).status_code,
            404,
        )
