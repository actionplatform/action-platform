"""app.services.projects.apps — register, inspect, sync, generate and import apps."""

from __future__ import annotations

import shutil
from pathlib import Path

from action_platform.testing.fixtures import git, template_repo
from app.services.workspace.checkout import Workspaces
from tests.support import ApiCase


class AppsCrudTest(ApiCase):
    def test_add_list_sync_remove(self):
        self.assertEqual(self.client.get("/api/apps").json(), [])

        created = self.client.post("/api/apps", json={"url": self.url})
        self.assertEqual(created.status_code, 201)
        id = created.json()["id"]

        rows = self.client.get("/api/apps").json()
        self.assertEqual(rows[0]["name"], "demo")
        self.assertEqual(rows[0]["url"], self.url)
        self.assertEqual(rows[0]["branch"], "feature/1")
        self.assertEqual(rows[0]["last_version"], "1.2.3")

        self.assertEqual(self.client.post(f"/api/apps/{id}/sync").status_code, 200)
        self.assertEqual(self.client.delete(f"/api/apps/{id}").status_code, 204)
        self.assertEqual(self.client.get(f"/api/apps/{id}").status_code, 400)

    def test_detail_and_git_state(self):
        id = self.add_app(on_main=False)

        detail = self.client.get(f"/api/apps/{id}").json()
        self.assertEqual(detail["project"]["name"], "demo")
        self.assertEqual(detail["url"], self.url)
        self.assertEqual(detail["source_host"]["repo"], "acme/demo")
        self.assertEqual(detail["latest_tag"], "v1.2.3")
        self.assertTrue(detail["clean"])

        audit = self.client.get(f"/api/apps/{id}/gitflow").json()
        self.assertTrue(audit["ok"])
        self.assertEqual(audit["checked_commits"], 1)

        self.assertEqual(
            self.client.get(f"/api/apps/{id}/commits?limit=5").json()[0]["subject"],
            "feat: add a",
        )

        branches = {
            b["name"]: b for b in self.client.get(f"/api/apps/{id}/branches").json()
        }
        self.assertTrue(branches["main"]["protected"])
        self.assertEqual(branches["feature/1"]["kind"], "feature")
        self.assertEqual(self.client.get(f"/api/apps/{id}/tags").json(), ["v1.2.3"])

    def test_releases_from_tags(self):
        id = self.add_app(on_main=False)

        rows = self.client.get(f"/api/apps/{id}/releases").json()

        self.assertEqual(rows[0]["tag"], "v1.2.3")
        self.assertEqual(rows[0]["component"], "")
        self.assertEqual(rows[0]["version"], "1.2.3")
        self.assertTrue(rows[0]["latest"])
        self.assertFalse(rows[0]["prerelease"])
        self.assertEqual(len(rows[0]["sha"]), 7)

    def test_nothing_is_kept_on_disk(self):
        id = self.add_app()

        self.client.get(f"/api/apps/{id}")
        self.client.post(f"/api/apps/{id}/sync")

        self.assertFalse(any(self.workspaces.glob("*")))


class UrlPolicyTest(ApiCase):
    def test_only_https_urls_are_cloned(self):
        self.setenv("AP_ALLOW_FILE_URLS", "0")

        for bad in [
            self.url,
            "ssh://git@github.com/acme/repo.git",
            "git@github.com:acme/repo.git",
            "/tmp/repo",
        ]:
            res = self.client.post("/api/apps", json={"url": bad})
            self.assertEqual(res.status_code, 400, bad)
            self.assertIn("https:// only", res.json()["detail"])

        self.setenv("ACTION_PLATFORM_GIT_HOSTS", "github.com")
        res = self.client.post(
            "/api/apps", json={"url": "https://gitlab.com/acme/repo.git"}
        )
        self.assertEqual(res.status_code, 400)
        self.assertIn("not allowed", res.json()["detail"])


class InitTest(ApiCase):
    def setUp(self):
        super().setUp()
        self.templates = template_repo(
            self.tmp_path / "templates", template="mini", rendered=True
        )
        self.setenv("ACTION_PLATFORM_TEMPLATES", str(self.templates))
        self.fake_push()

    def test_generates_pushes_and_registers(self):
        res = self.client.post(
            "/api/apps/init",
            json={
                "type": "web",
                "stack": "python",
                "template": "mini",
                "name": "Orders Api",
                "description": "orders",
                "package_name": "orders",
                "ci": "gitlab",
                "credentials": {"kind": "github", "token": "t", "owner": "acme"},
            },
        )

        self.assertEqual(res.status_code, 201, res.text)
        body = res.json()
        self.assertEqual(body["name"], "orders-api")
        self.assertTrue(body["pushed"])
        self.assertTrue(body["url"].endswith(".git"))

        self.assertNotIn("path", body)
        remote = Path(body["url"].removeprefix("file://"))
        self.assertIn(
            "orders/__init__.py", git(remote, "ls-tree", "-r", "--name-only", "main")
        )
        self.assertIn("orders", shown(remote, "README.md"))
        self.assertIn('ci = "gitlab"', shown(remote, "platform.toml"))
        self.assertIn('repo = "acme/orders-api"', shown(remote, "platform.toml"))
        self.assertEqual(shown(remote, "LICENSE"), "none Orders Api")
        self.assertFalse(any(self.workspaces.glob("*")))

        detail = self.client.get(f"/api/apps/{body['id']}").json()
        self.assertEqual(detail["branch"], "main")
        self.assertTrue(detail["clean"])
        self.assertEqual(self.client.get("/api/apps").json()[0]["name"], "orders-api")

    def test_licence_and_author_are_the_caller_s_and_the_repository_private(self):
        res = self.client.post(
            "/api/apps/init",
            json={
                "type": "web",
                "stack": "python",
                "template": "mini",
                "name": "Billing",
                "license": "mit",
                "author": "Acme Inc",
                "credentials": {"kind": "gitlab", "token": "t", "owner": "acme"},
            },
        )

        self.assertEqual(res.status_code, 201, res.text)
        remote = Path(res.json()["url"].removeprefix("file://"))
        self.assertEqual(shown(remote, "LICENSE"), "mit Acme Inc")
        self.assertIn('kind = "gitlab"', shown(remote, "platform.toml"))
        self.assertEqual(self.pushed_private, [True])

    def test_an_unknown_licence_is_refused(self):
        res = self.client.post(
            "/api/apps/init",
            json={
                "type": "web",
                "stack": "python",
                "template": "mini",
                "name": "Billing",
                "license": "gpl",
                "credentials": {"kind": "github", "token": "t", "owner": "acme"},
            },
        )

        self.assertEqual(res.status_code, 400)
        self.assertIn("unknown license", res.json()["detail"])

    def test_needs_a_host_to_push_to(self):
        res = self.client.post(
            "/api/apps/init",
            json={"type": "web", "stack": "python", "name": "plain"},
        )

        self.assertEqual(res.status_code, 400)
        self.assertIn("source host", res.json()["detail"])
        self.assertEqual(self.client.get("/api/apps").json(), [])

    def test_unknown_type_is_400(self):
        res = self.client.post("/api/apps/init", json={"type": "nope", "name": "x"})

        self.assertEqual(res.status_code, 400)
        self.assertIn("unknown type", res.json()["detail"])


class LegacyImportCase(ApiCase):
    def setUp(self):
        super().setUp()
        self.setenv(
            "ACTION_PLATFORM_TEMPLATES", str(template_repo(self.tmp_path / "official"))
        )
        self.bare = self.tmp_path / "legacy"
        self.bare.mkdir()
        (self.bare / "pyproject.toml").write_text(
            '[project]\nname = "legacy"\n', encoding="utf-8"
        )
        git(self.bare, "init", "-q", "-b", "main")
        git(self.bare, "add", "-A")
        git(self.bare, "commit", "-q", "-m", "chore: legacy")


class ImportWithInstallTest(LegacyImportCase):
    def test_a_kept_jenkinsfile_is_reported_with_its_stages(self):
        (self.bare / "Jenkinsfile").write_text("pipeline {}\n", encoding="utf-8")
        git(self.bare, "add", "-A")
        git(self.bare, "commit", "-q", "-m", "ci: jenkins")

        res = self.client.post(
            "/api/apps",
            json={"url": self.bare.as_uri(), "install": {"type": "web"}},
        )

        self.assertEqual(res.status_code, 201, res.text)
        report = res.json()["report"]
        self.assertEqual(report["ci"], "jenkins")
        self.assertEqual(report["detected_ci"], ["jenkins"])
        self.assertIn("apCheck(language: 'python')", report["ci_snippet"])
        self.assertFalse(any(".github" in f for f in res.json()["installed"]))

    def test_a_clone_that_runs_too_long_answers_a_retryable_code(self):
        import subprocess
        from unittest.mock import patch

        from action_platform.core.flow.local.repository import Repository
        from app.services.workspace import checkout

        timeout = subprocess.TimeoutExpired(["git", "clone"], 120)
        reported = []

        with (
            patch.object(Repository, "clone", side_effect=timeout),
            patch.object(checkout, "report", side_effect=reported.append),
        ):
            res = self.client.post("/api/apps", json={"url": self.bare.as_uri()})

        self.assertEqual(res.status_code, 504, res.text)
        detail = res.json()["detail"]
        self.assertEqual(detail["code"], "clone_timeout")
        self.assertTrue(detail["retryable"])
        self.assertIn("too large", detail["hint"])
        self.assertIn("120s", detail["reason"])
        self.assertEqual(reported, [timeout])
        self.assertEqual(self.client.get("/api/apps").json(), [])

    def test_an_unexpected_clone_failure_is_reported(self):
        from unittest.mock import patch

        from action_platform.core.flow.local.repository import Repository
        from app.services.workspace import checkout

        broken = OSError("no space left on device")
        reported = []

        with (
            patch.object(Repository, "clone", side_effect=broken),
            patch.object(checkout, "report", side_effect=reported.append),
        ):
            res = self.client.post("/api/apps", json={"url": self.bare.as_uri()})

        self.assertEqual(res.status_code, 502, res.text)
        self.assertEqual(res.json()["detail"]["code"], "clone_failed")
        self.assertTrue(res.json()["detail"]["retryable"])
        self.assertEqual(reported, [broken])

    def test_refused_without_install_then_installed(self):
        refused = self.client.post("/api/apps", json={"url": self.bare.as_uri()})
        self.assertEqual(refused.status_code, 422)
        self.assertEqual(refused.json()["detail"]["code"], "needs_install")

        res = self.client.post(
            "/api/apps",
            json={
                "url": self.bare.as_uri(),
                "install": {"type": "web", "ci": "github"},
            },
        )
        self.assertEqual(res.status_code, 201, res.text)
        body = res.json()
        self.assertIn("platform.toml", body["installed"])
        self.assertEqual(body["name"], "legacy")

        detail = self.client.get(f"/api/apps/{body['id']}").json()
        self.assertEqual(detail["project"]["language"], "python")
        self.assertEqual(detail["project"]["name"], "legacy")
        self.assertFalse(detail["clean"])
        self.assertIn(
            "platform.toml",
            self.client.get(f"/api/apps/{body['id']}/changes").json()["files"],
        )


class InstallOnRegisteredAppTest(LegacyImportCase):
    def setUp(self):
        super().setUp()
        from app.repositories.workspace.source import get_registry

        self.entry = Workspaces(get_registry()).adopt(
            self.bare.as_uri(), "legacy", require_manifest=False
        )

    def listed(self) -> list[str]:
        return [a["id"] for a in self.client.get("/api/apps").json()]

    def install(self, url: str, ci: str):
        return self.client.post(
            "/api/apps", json={"url": url, "install": {"type": "web", "ci": ci}}
        )

    def test_a_failed_install_keeps_the_entry_it_did_not_create(self):
        res = self.install(self.bare.as_uri(), "nope")

        self.assertEqual(res.status_code, 400, res.text)
        self.assertIn(self.entry.id, self.listed())

    def test_installs_on_an_entry_already_registered(self):
        res = self.install(self.bare.as_uri(), "github")

        self.assertEqual(res.status_code, 201, res.text)
        self.assertEqual(res.json()["id"], self.entry.id)
        self.assertIn("platform.toml", res.json()["installed"])
        self.assertIn(self.entry.id, self.listed())

    def test_a_failed_install_of_a_new_repository_leaves_nothing(self):
        other = Path(shutil.copytree(self.bare, self.tmp_path / "other"))

        res = self.install(other.as_uri(), "nope")

        self.assertEqual(res.status_code, 400, res.text)
        self.assertEqual(self.listed(), [self.entry.id])


class ImportedAppWithoutPlatformTest(LegacyImportCase):
    def setUp(self):
        super().setUp()
        from app.repositories.workspace.source import get_registry

        self.registry = get_registry()
        self.entry = Workspaces(self.registry).adopt(
            self.bare.as_uri(), "legacy", require_manifest=False
        )

    def test_the_clone_stays_clean(self):
        changes = self.client.get(f"/api/apps/{self.entry.id}/changes").json()

        self.assertEqual(changes, {"files": [], "clean": True})

    def test_another_spelling_of_the_url_is_the_same_app(self):
        for spelling in (self.bare.as_uri() + "/", self.bare.as_uri() + "//"):
            self.assertEqual(self.registry.by_url(spelling).id, self.entry.id)

    def test_install_goes_onto_the_existing_app(self):
        res = self.client.post(
            "/api/apps",
            json={
                "url": self.bare.as_uri() + "/",
                "install": {"type": "plugin", "ci": "github"},
            },
        )

        self.assertEqual(res.status_code, 201, res.text)
        self.assertEqual(res.json()["id"], self.entry.id)
        self.assertEqual(
            [a["id"] for a in self.client.get("/api/apps").json()], [self.entry.id]
        )
        self.assertIn(
            "platform.toml",
            self.client.get(f"/api/apps/{self.entry.id}/changes").json()["files"],
        )
        manifest = self.client.get(f"/api/apps/{self.entry.id}/manifest").json()
        self.assertIn('type = "plugin"', manifest["content"])


class BranchWithoutPlatformTest(LegacyImportCase):
    def test_a_branch_without_platform_toml_gets_it_back_as_a_pending_edit(self):
        from app.repositories.workspace.source import get_registry

        git(self.bare, "branch", "before")
        manifest = '[project]\nname = "legacy"\ntype = "plugin"\nlanguage = "python"\n'
        (self.bare / "platform.toml").write_text(manifest, encoding="utf-8")
        git(self.bare, "add", "-A")
        git(self.bare, "commit", "-q", "-m", "chore: install platform")

        registry = get_registry()
        entry = Workspaces(registry).adopt(self.bare.as_uri(), "legacy")
        registry.set_branch(entry.id, "before")

        self.client.get(f"/api/apps/{entry.id}/manifest")

        self.assertIn(
            "platform.toml",
            self.client.get(f"/api/apps/{entry.id}/changes").json()["files"],
        )


class DraftsSurviveSyncTest(LegacyImportCase):
    def _import(self) -> str:
        return self.client.post(
            "/api/apps",
            json={
                "url": self.bare.as_uri(),
                "install": {"type": "web", "ci": "github"},
            },
        ).json()["id"]

    def test_a_draft_survives_a_sync(self):
        id = self._import()
        manifest = self.client.get(f"/api/apps/{id}/manifest").json()["content"]
        self.client.put(
            f"/api/apps/{id}/manifest",
            json={
                "content": manifest.replace('name = "legacy"', 'name = "legacy-local"')
            },
        )
        self.client.post(f"/api/apps/{id}/manifest/export")
        (self.bare / "README.md").write_text("# legacy\n", encoding="utf-8")
        git(self.bare, "add", "-A")
        git(self.bare, "commit", "-q", "-m", "docs: readme")

        res = self.client.post(f"/api/apps/{id}/sync")

        self.assertEqual(res.status_code, 200, res.text)
        self.assertIn(
            "legacy-local",
            self.client.get(f"/api/apps/{id}/manifest").json()["content"],
        )
        self.assertIn(
            "platform.toml", self.client.get(f"/api/apps/{id}/changes").json()["files"]
        )


class SyncWithoutHostAccessTest(ApiCase):
    def test_sync_reads_the_refs_and_fetches_nothing(self):
        from unittest import mock

        from action_platform.core.flow.local.repository import Repository

        id = self.add_app(on_main=False)
        git(self.repo, "checkout", "-q", "-b", "feature/2")

        with mock.patch.object(Repository, "clone") as clone:
            res = self.client.post(f"/api/apps/{id}/sync")

        self.assertEqual(res.status_code, 200, res.text)
        clone.assert_not_called()
        names = {b["name"] for b in self.client.get(f"/api/apps/{id}/branches").json()}
        self.assertIn("feature/2", names)

    def test_a_merged_branch_deleted_on_the_remote_returns_to_main(self):
        id = self.add_app(on_main=False)
        git(self.repo, "checkout", "-q", "main")
        git(
            self.repo,
            "merge",
            "-q",
            "--no-ff",
            "-m",
            "Merge pull request #1",
            "feature/1",
        )
        git(self.repo, "branch", "-q", "-D", "feature/1")

        res = self.client.post(f"/api/apps/{id}/sync")

        self.assertEqual(res.status_code, 200, res.text)
        self.assertEqual(self.client.get(f"/api/apps/{id}").json()["branch"], "main")

    def test_a_remote_that_refuses_the_refs_is_a_400_with_a_reason(self):
        from app.repositories.workspace.source import get_registry

        id = self.add_app()
        registry = get_registry()
        entry = registry.get(id)
        entry.url = "https://github.com/acme/private.git"
        registry.register(entry)

        res = self.client.post(f"/api/apps/{id}/sync")

        self.assertEqual(res.status_code, 400, res.text)
        self.assertIn("code host", res.json()["detail"])


def shown(remote: Path, path: str) -> str:
    return git(remote, "show", f"main:{path}")


class InstallFailureTest(LegacyImportCase):
    def install(self):
        return self.client.post(
            "/api/apps",
            json={
                "url": self.bare.as_uri(),
                "install": {"type": "web", "language": "python", "ci": "none"},
            },
        )

    def clone_failing_after(self, error: BaseException):
        from action_platform.core.flow.local.repository import Repository

        original = Repository.clone.__func__
        calls: list[str] = []

        def clone(cls, url, path, *args, **kwargs):
            calls.append(url)

            if len(calls) > 1:
                raise error

            return original(cls, url, path, *args, **kwargs)

        return classmethod(clone)

    def test_an_unexpected_install_error_is_typed_and_leaves_nothing(self):
        from unittest.mock import patch

        from app.services.projects.apps import inventory

        with patch.object(inventory, "install", side_effect=RuntimeError("boom")):
            res = self.install()

        self.assertEqual(res.status_code, 502, res.text)
        detail = res.json()["detail"]
        self.assertEqual(detail["code"], "install_failed")
        self.assertIn("installing the platform", detail["detail"])
        self.assertIn("boom", detail["detail"])
        self.assertIn("no app was registered", detail["detail"])
        self.assertEqual(self.client.get("/api/apps").json(), [])

    def test_a_clone_for_the_install_that_times_out_leaves_nothing(self):
        import subprocess
        from unittest.mock import patch

        from action_platform.core.flow.local.repository import Repository

        timeout = subprocess.TimeoutExpired(["git", "clone"], 300)

        with patch.object(Repository, "clone", self.clone_failing_after(timeout)):
            res = self.install()

        self.assertEqual(res.status_code, 504, res.text)
        detail = res.json()["detail"]
        self.assertEqual(detail["code"], "clone_timeout")
        self.assertIn("no app was registered", detail["detail"])
        self.assertEqual(self.client.get("/api/apps").json(), [])

    def test_a_clone_for_the_install_that_breaks_leaves_nothing(self):
        from unittest.mock import patch

        from action_platform.core.flow.local.repository import Repository

        broken = OSError("no space left on device")

        with patch.object(Repository, "clone", self.clone_failing_after(broken)):
            res = self.install()

        self.assertEqual(res.status_code, 502, res.text)
        detail = res.json()["detail"]
        self.assertEqual(detail["code"], "clone_failed")
        self.assertIn("no app was registered", detail["detail"])
        self.assertEqual(self.client.get("/api/apps").json(), [])
