"""app.services.workspace.Workspaces.at_tag — readiness and deploy judge the files at the release tag, not whatever the clone holds."""

from __future__ import annotations

import unittest
from pathlib import Path
from unittest import mock

from action_platform.core.context import Check
from action_platform.testing.fixtures import PLATFORM, TempCase, git, repo_with_origin
from app.core.errors import Gone
from app.repositories.workspace.registry import Entry
from app.schemas import DeployRequest
from app.services.deployments import DeploymentsService
from app.services.releases.readiness import ReadinessService
from app.services.workspace import Workspaces


class Case(TempCase):
    def setUp(self):
        super().setUp()
        self.work = repo_with_origin(self.tmp_path, {"platform.toml": PLATFORM})
        origin = self.tmp_path / "origin.git"
        self.clone = self.tmp_path / "workspaces" / "app1"
        self.clone.parent.mkdir()
        git(self.tmp_path, "clone", "-q", str(origin), str(self.clone))
        entry = Entry(
            id="app1",
            name="demo",
            url=str(origin),
            path=str(self.clone),
            default_branch="main",
        )
        self.registry = mock.Mock(drafts=None)
        self.registry.get.return_value = entry
        self.registry.workspaces = self.clone.parent
        self.workspaces = Workspaces(self.registry, ttl=3600)

    def commit(self, name: str, text: str | None, message: str) -> None:
        path = self.work / name

        if text is None:
            git(self.work, "rm", "-q", name)
        else:
            path.write_text(text, encoding="utf-8")
            git(self.work, "add", "-A")

        git(self.work, "commit", "-qm", message)
        git(self.work, "push", "-q", "origin", "main")

    def tag(self, name: str) -> None:
        git(self.work, "tag", "-a", name, "-m", name)
        git(self.work, "push", "-q", "origin", name)


class AtTagTest(Case):
    def test_the_file_only_at_the_tag_is_there(self):
        self.commit("template.yaml", "stack\n", "feat: template")
        self.tag("v0.1.1")
        self.commit("template.yaml", None, "chore: drop template")

        with self.workspaces.at_tag("app1", "0.1.1") as (tag, root):
            self.assertEqual(tag, "v0.1.1")
            self.assertTrue((root / "template.yaml").exists())

        self.assertFalse((self.clone / "template.yaml").exists())

    def test_the_file_only_on_head_is_not_there(self):
        self.tag("v0.1.1")
        self.commit("template.yaml", "stack\n", "feat: template")

        with self.workspaces.at_tag("app1", "v0.1.1") as (_, root):
            self.assertFalse((root / "template.yaml").exists())

        self.assertTrue((self.clone / "template.yaml").exists())

    def test_a_tag_made_after_the_clone_was_leveled_is_fetched(self):
        self.workspaces.checkout("app1")
        self.commit("template.yaml", "stack\n", "feat: template")
        self.tag("v0.1.1")

        with self.workspaces.at_tag("app1", "v0.1.1") as (_, root):
            self.assertTrue((root / "template.yaml").exists())

    def test_a_tag_moved_on_the_remote_is_followed(self):
        self.tag("v0.1.1")
        self.workspaces.checkout("app1", fresh=True)
        self.commit("template.yaml", "stack\n", "feat: template")
        git(self.work, "tag", "-f", "-a", "v0.1.1", "-m", "v0.1.1")
        git(self.work, "push", "-q", "-f", "origin", "v0.1.1")

        with self.workspaces.at_tag("app1", "v0.1.1") as (_, root):
            self.assertTrue((root / "template.yaml").exists())

    def test_the_clone_and_its_worktrees_are_left_as_they_were(self):
        self.tag("v0.1.1")
        before = git(self.clone, "rev-parse", "--abbrev-ref", "HEAD")

        with self.workspaces.at_tag("app1", "v0.1.1") as (_, root):
            kept = root

        self.assertFalse(kept.exists())
        self.assertEqual(git(self.clone, "rev-parse", "--abbrev-ref", "HEAD"), before)
        self.assertEqual(git(self.clone, "worktree", "list").count("\n"), 0)

    def test_an_unknown_release_is_refused(self):
        with (
            self.assertRaises(Gone),
            self.workspaces.at_tag("app1", "9.9.9"),
        ):
            pass


class ReadinessAtTagTest(Case):
    def seen(self) -> list[Path]:
        roots: list[Path] = []

        def factory(**kwargs):
            roots.append(kwargs["repo_root"])
            present = (kwargs["repo_root"] / "template.yaml").exists()
            tool = mock.Mock()
            tool.check_readiness.return_value = [Check("template.present", present, "")]

            return tool

        service = ReadinessService(self.registry, configs=mock.Mock())
        service.configs.config.return_value = mock.Mock(targets=[], ci=[])

        with (
            mock.patch(
                "app.services.releases.readiness.Workspaces",
                return_value=self.workspaces,
            ),
            mock.patch("app.services.releases.readiness.auth.apply", lambda c, _: c),
            mock.patch("app.services.releases.readiness.ActionPlatform", factory),
        ):
            self.result = service.check("app1", "v0.1.1", "test")

        return roots

    def test_it_passes_when_the_file_exists_only_at_the_tag(self):
        self.commit("template.yaml", "stack\n", "feat: template")
        self.tag("v0.1.1")
        self.commit("template.yaml", None, "chore: drop template")

        roots = self.seen()

        self.assertTrue(self.result[0].ok)
        self.assertNotEqual(roots[0], self.clone)

    def test_it_fails_when_the_file_exists_only_on_head(self):
        self.tag("v0.1.1")
        self.commit("template.yaml", "stack\n", "feat: template")

        self.seen()

        self.assertFalse(self.result[0].ok)


class DeployAtTagTest(Case):
    def test_the_deploy_builds_from_the_tag_contents(self):
        self.commit("template.yaml", "tagged\n", "feat: template")
        self.tag("v0.1.1")
        self.commit("template.yaml", "head\n", "fix: template")
        built: list[str] = []

        service = DeploymentsService(self.registry, configs=mock.Mock())

        def tool(id, root=None):
            deployer = mock.Mock()
            deployer.deploy.side_effect = (
                lambda **_: built.append((root / "template.yaml").read_text()) or []
            )

            return mock.Mock(deploy=deployer.deploy, deployer=deployer)

        with (
            mock.patch(
                "app.services.deployments.service.Workspaces",
                return_value=self.workspaces,
            ),
            mock.patch.object(service, "_tool", tool),
        ):
            service.deploy("app1", DeployRequest(stage="test", version="0.1.1"))

        self.assertEqual(built, ["tagged\n"])
        self.assertEqual((self.clone / "template.yaml").read_text(), "head\n")


if __name__ == "__main__":
    unittest.main()
