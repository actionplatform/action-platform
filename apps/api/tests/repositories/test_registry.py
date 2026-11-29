"""app.repositories.workspace.registry keeps the rows; Workspaces.adopt checks a temporary clone, refuses what it must, keeps nothing on disk."""

from __future__ import annotations

from action_platform.testing.fixtures import git
from tests.support import ApiCase, migrated_url


class RegistryTest(ApiCase):
    def setUp(self):
        super().setUp()
        from app.core.db import Database
        from app.repositories.workspace.registry import DbStore, Registry
        from app.services.workspace.checkout import Workspaces

        database = Database(migrated_url(self.tmp_path / "registry.db"))
        self.registry = Registry(DbStore(database), root=self.tmp_path / "home")
        self.adopter = Workspaces(self.registry)

    def test_adopts_without_keeping_a_clone_and_removes(self):
        entry = self.adopter.adopt(self.url)

        self.assertEqual(entry.name, "demo")
        self.assertEqual(entry.default_branch, "feature/1")
        self.assertFalse(any(self.workspaces.glob("*")))
        self.assertEqual(self.adopter.adopt(self.url).id, entry.id)

        with self.adopter.scratch(entry.id) as (_, root):
            self.assertTrue((root / "platform.toml").exists())

        self.assertFalse(root.exists())

        self.registry.remove(entry.id)

        self.assertEqual(self.registry.list(), [])


    def test_scratch_clones_with_the_entry_credentials(self):
        from unittest.mock import patch

        from action_platform.core.flow.local import git as git_module
        from action_platform.core.flow.local.repository import Repository
        from app.schemas.common import SourceCredentials
        from app.services.workspace import git_auth

        entry = self.adopter.adopt(self.url)
        seen = []
        clone = Repository.clone

        def spy(url, path, **kwargs):
            seen.append(dict(git_module.AUTH_ENV.get() or {}))
            return clone(url, path, **kwargs)

        asked = []

        def resolver(registry_id):
            asked.append(registry_id)
            return SourceCredentials(kind="github", token="t0k3n")

        git_auth.use_resolver(resolver)
        self.addCleanup(git_auth.use_resolver, None)

        with (
            patch.object(Repository, "clone", side_effect=spy),
            self.adopter.scratch(entry.id),
        ):
            pass

        self.assertEqual(asked, [entry.id])
        self.assertEqual(seen[0].get("AP_GIT_TOKEN"), "t0k3n")

    def test_scratch_keeps_the_request_credentials(self):
        from app.schemas.common import SourceCredentials
        from app.services.workspace import git_auth

        entry = self.adopter.adopt(self.url)
        asked = []
        git_auth.use_resolver(lambda registry_id: asked.append(registry_id))
        self.addCleanup(git_auth.use_resolver, None)

        with (
            git_auth.git_auth(SourceCredentials(kind="github", token="req")),
            self.adopter.scratch(entry.id),
        ):
            pass

        self.assertEqual(asked, [])

    def test_refuses_repo_without_platform(self):
        bare = self.tmp_path / "plain"
        bare.mkdir()
        git(bare, "init", "-q")
        (bare / "x").write_text("x", encoding="utf-8")
        git(bare, "add", "x")
        git(bare, "commit", "-q", "-m", "chore: x")

        with self.assertRaisesRegex(Exception, "platform.toml"):
            self.adopter.adopt(bare.as_uri())
        self.assertFalse(any(self.workspaces.glob("*")))

    def test_refuses_non_https_url(self):
        with self.assertRaisesRegex(Exception, "https:// only"):
            self.adopter.adopt("/some/local/path")

    def test_refuses_escaping_symlinks(self):
        evil = self.tmp_path / "evil"
        evil.mkdir()
        (evil / "platform.toml").write_text(
            '[project]\nname = "evil"\ntype = "web"\nlanguage = "python"\n',
            encoding="utf-8",
        )
        (evil / "secrets").symlink_to(self.tmp_path)
        (evil / "inside").symlink_to("platform.toml")
        git(evil, "init", "-q", "-b", "main")
        git(evil, "add", "-A")
        git(evil, "commit", "-q", "-m", "chore: evil")

        res = self.client.post("/api/apps", json={"url": evil.as_uri()})

        self.assertEqual(res.status_code, 400, res.text)
        self.assertIn("symlinks that point outside", res.json()["detail"])
        self.assertIn("secrets", res.json()["detail"])
        self.assertNotIn("inside", res.json()["detail"])
        self.assertEqual(self.client.get("/api/apps").json(), [])
