"""app.services.templates — the official matrix merged with an organization's template sources."""

from __future__ import annotations

from pathlib import Path
from unittest import mock

from action_platform.testing.fixtures import git, template_repo
from app.services.templates import published
from tests.support import ApiCase


class CatalogCase(ApiCase):
    def setUp(self):
        super().setUp()
        self.setenv(
            "ACTION_PLATFORM_TEMPLATES", str(template_repo(self.tmp_path / "official"))
        )

    def committed(self, root: Path, branch: str = "v1") -> Path:
        git(root, "init", "-q", "-b", branch)
        git(root, "add", "-A")
        git(root, "commit", "-q", "-m", "chore: templates")
        return root


class MergedMatrixTest(CatalogCase):
    def test_custom_catalog_and_broken_source(self):
        custom = self.committed(
            template_repo(self.tmp_path / "custom", stack="go", template="gin")
        )

        res = self.client.post(
            "/api/matrix",
            json={
                "sources": [
                    {"name": "acme", "url": custom.as_uri(), "ref": "v1"},
                    {"name": "broken", "url": (self.tmp_path / "missing").as_uri()},
                ]
            },
        )

        self.assertEqual(res.status_code, 200, res.text)
        body = res.json()
        sources = {s["name"]: s for s in body["sources"]}
        self.assertTrue(sources["official"]["ok"])
        self.assertTrue(sources["acme"]["ok"])
        self.assertFalse(sources["broken"]["ok"])
        self.assertTrue(sources["broken"]["error"])
        by_source = {(p["source"], p["stack"]) for p in body["projects"]}
        self.assertIn(("official", "python"), by_source)
        self.assertIn(("acme", "go"), by_source)

    def test_plain_repository_is_one_template_and_generates(self):
        plain = self.tmp_path / "starter"
        (plain / "app").mkdir(parents=True)
        (plain / "app" / "main.py").write_text("print('hi')\n", encoding="utf-8")
        (plain / "pyproject.toml").write_text(
            '[project]\nname = "starter"\n', encoding="utf-8"
        )
        self.committed(plain, branch="main")
        spec = {"name": "starter", "url": plain.as_uri(), "ref": "main"}

        matrix = self.client.post("/api/matrix", json={"sources": [spec]}).json()
        mine = [p for p in matrix["projects"] if p["source"] == "starter"]
        self.assertEqual(len(mine), 1)
        self.assertEqual(
            (mine[0]["stack"], mine[0]["template"], mine[0]["plain"]),
            ("python", "starter", True),
        )

        self.fake_push()
        res = self.client.post(
            "/api/apps/init",
            json={
                "type": "web",
                "stack": "python",
                "template": "starter",
                "name": "My Service",
                "source": spec,
                "credentials": {"kind": "github", "token": "t", "owner": "acme"},
            },
        )
        self.assertEqual(res.status_code, 201, res.text)
        created = res.json()
        detail = self.client.get(f"/api/apps/{created['id']}").json()
        self.assertEqual(created["name"], "my-service")
        self.assertEqual(detail["project"]["language"], "python")
        self.assertEqual(detail["project"]["type"], "web")
        remote = Path(created["url"].removeprefix("file://"))
        files = git(remote, "ls-tree", "-r", "--name-only", "main").splitlines()
        self.assertIn("app/main.py", files)
        self.assertIn("platform.toml", files)
        self.assertEqual(
            git(remote, "show", "main:LAST_VERSION"),
            "0.0.0",
        )

    def test_source_ref_is_validated(self):
        res = self.client.post(
            "/api/matrix",
            json={
                "sources": [
                    {
                        "name": "evil",
                        "url": self.url,
                        "ref": "--upload-pack=touch /tmp/pwned",
                    }
                ]
            },
        )

        evil = next(s for s in res.json()["sources"] if s["name"] == "evil")
        self.assertFalse(evil["ok"])
        self.assertIn("invalid git ref", evil["error"])


class ShippedIndexTest(ApiCase):
    def test_the_indexes_come_from_the_package_without_a_url(self):
        with mock.patch.object(published.urllib.request, "urlopen") as urlopen:
            templates = published.TemplatesIndex(
                "", shipped=published.bundled.templates_index
            ).get()
            plugins = published.plugins_index.get()

        urlopen.assert_not_called()
        self.assertTrue(templates["projects"])
        self.assertIn("plugins", plugins)
