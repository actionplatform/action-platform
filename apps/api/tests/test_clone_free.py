"""The API without clones: an app whose registry entry has a url but nothing on disk, and whose clone fails, still answers every read from its code host."""

from __future__ import annotations

import shutil
import subprocess
import unittest
from datetime import datetime
from pathlib import Path
from unittest import mock

from action_platform.core.context import (
    CommitRow,
    MergeRef,
    PRRef,
    PullRequestState,
    TagRow,
)
from action_platform.core.flow.hosted.remote import RemoteRefs
from tests.test_access import GateCase

try:
    from fastapi.testclient import TestClient
except ImportError:
    TestClient = None

URL = "https://github.com/acme/demo.git"
TOML = '[project]\nname = "demo"\ntype = "web"\nlanguage = "python"\n'
GITFLOW = "on:\n  pull_request:\njobs:\n  gitflow:\n    runs-on: ubuntu-latest\n"
STAMP = datetime(2026, 11, 27, 10)
READS = ("gitflow", "commits", "branches", "tags", "releases", "manifest")


class HostRepository:
    """A repository the way a code host's API answers it, held in memory."""

    def __init__(self) -> None:
        self.files = {
            "platform.toml": TOML,
            "LAST_VERSION": "1.0.0\n",
            ".github/workflows/gitflow.yml": GITFLOW,
        }
        self.refs = RemoteRefs(
            branches={"main": "m1abcdef", "feature/7-login": "f1abcdef"},
            tags={"v1.0.0": "t1abcdef"},
            default_branch="main",
        )

    def file(self, repo: str, ref: str, path: str) -> str | None:
        return self.files.get(path)

    def listing(self, repo: str, ref: str, path: str) -> list[str]:
        return [name for name in self.files if name.rpartition("/")[0] == path]

    def commits(self, repo, ref, limit=50, path=None) -> list[CommitRow]:
        return [
            CommitRow(sha="m1abcdef", subject="feat: login", author="Ada", date=STAMP)
        ]

    def compare(self, repo: str, base: str, head: str) -> list[CommitRow]:
        return []

    def tags(self, repo: str) -> list[TagRow]:
        return [
            TagRow(
                name="v1.0.0",
                sha="t1abcdef",
                date=STAMP,
                subject="chore(release): 1.0.0",
            )
        ]

    def releases(self, repo: str) -> list:
        return []

    def pull_requests(self, repo: str, since=None) -> list:
        return []


class CloneFreeCase(GateCase):
    """An app registered with a GitHub url and a connected host, its clone removed and every new clone refused; the host answers from `self.host`."""

    def setUp(self):
        super().setUp()
        from app.core.db.models import App, RegistryEntry, SourceHost
        from app.repositories.configuration.config_store import ConfigStore
        from app.repositories.workspace.snapshots import SnapshotStore
        from app.repositories.workspace.source import get_registry

        self.registry_id = self.register()
        self.registry = get_registry()
        path = Path(self.registry.get(self.registry_id).path)

        with self.app.state.db.session() as s:
            s.get(RegistryEntry, self.registry_id).url = URL
            s.add(
                SourceHost(
                    id="h1",
                    organization_id=self.org["id"],
                    kind="github",
                    name="GitHub",
                    auth_kind="token",
                    token_encrypted=self.app.state.sealer.seal("ghp"),
                )
            )
            s.get(App, "a1").source_host_id = "h1"

        ConfigStore(self.app.state.db).set(
            self.registry_id, {"source_host": {"kind": "github", "repo": "acme/demo"}}
        )
        SnapshotStore(self.app.state.db).delete(self.registry_id)
        shutil.rmtree(path)
        self.path = path
        self.host = HostRepository()

        for patcher in self.patches():
            patcher.start()
            self.addCleanup(patcher.stop)

    def patches(self) -> list:
        from action_platform.core.flow.local.repository import Repository
        from action_platform.providers.source.github import SourceGithub

        refused = subprocess.CalledProcessError(
            128, "git clone", stderr="fatal: could not read Username"
        )

        return [
            mock.patch.object(Repository, "clone", side_effect=refused),
            mock.patch(
                "app.services.workspace.host.build_source_host",
                side_effect=lambda *a, **k: self.host,
            ),
            mock.patch(
                "app.services.workspace.host.remote_refs",
                side_effect=lambda url: self.host.refs,
            ),
            mock.patch.multiple(
                SourceGithub,
                releases=mock.Mock(side_effect=self.host.releases),
                pull_requests=mock.Mock(side_effect=self.host.pull_requests),
            ),
        ]

    def get(self, path: str):
        res = self.client.get(
            f"/api/v1/apps/{self.registry_id}{path}", headers=self.h()
        )
        self.assertEqual(res.status_code, 200, f"{path}: {res.text}")

        return res.json()


@unittest.skipUnless(TestClient, "fastapi is not installed")
class CloneFreeReadsTest(CloneFreeCase):
    def test_the_app_detail_comes_from_the_host(self):
        detail = self.get("")

        self.assertEqual(detail["project"]["name"], "demo")
        self.assertEqual(detail["last_version"], "1.0.0")
        self.assertEqual(detail["latest_tag"], "v1.0.0")
        self.assertFalse(self.path.exists())

    def test_every_read_answers_without_a_clone(self):
        answers = {name: self.get(f"/{name}") for name in READS}

        self.assertEqual(answers["tags"], ["v1.0.0"])
        self.assertEqual(answers["releases"][0]["tag"], "v1.0.0")
        self.assertEqual(answers["commits"][0]["subject"], "feat: login")
        self.assertEqual(
            {b["name"] for b in answers["branches"]}, {"main", "feature/7-login"}
        )
        self.assertIn('name = "demo"', answers["manifest"]["content"])
        self.assertTrue(answers["gitflow"]["ok"])
        self.assertFalse(self.path.exists())

    def test_imports_take_the_tags_from_the_host(self):
        res = self.client.post("/api/v1/projects/p1/apps/a1/imports", headers=self.h())

        self.assertEqual(res.status_code, 201, res.text)
        self.assertEqual([r["tag"] for r in res.json()["releases"]], ["v1.0.0"])
        self.assertIsNone(res.json()["errors"]["tags"])

    def test_protection_reads_the_ci_files_from_the_host(self):
        from action_platform.core.flow.protection import ProtectionState

        provider = mock.Mock()
        provider.contexts.return_value = ()
        provider.status.return_value = ProtectionState("github")

        with mock.patch(
            "app.services.protection.service.build_branch_protection",
            return_value=provider,
        ):
            res = self.client.get(
                "/api/v1/projects/p1/apps/a1/protection?refresh=true", headers=self.h()
            )

        self.assertEqual(res.status_code, 200, res.text)
        policy = provider.status.call_args.args[0]
        self.assertEqual(policy.branches, ("main",))
        self.assertIn("gitflow", policy.checks)
        self.assertNotIn("cannot read", res.json()["state"]["error"] or "")

    def test_a_host_that_does_not_answer_is_reported_not_hidden(self):
        from action_platform.core.exception import ProviderError

        self.host.tags = mock.Mock(side_effect=ProviderError("graphql down"))

        res = self.client.get(f"/api/v1/apps/{self.registry_id}", headers=self.h())

        self.assertEqual(res.status_code, 502, res.text)
        self.assertIn("could not read Username", res.text)


class TreeRepository(HostRepository):
    """`HostRepository` that also answers whole trees and archives, the way GitHub does."""

    def detect(self, remote_url: str) -> bool:
        return "github.com" in remote_url

    def tree(self, repo: str, ref: str) -> list[str]:
        return sorted(self.files)

    def archive(self, repo: str, ref: str, dest: Path) -> None:
        for name, text in self.files.items():
            (dest / name).parent.mkdir(parents=True, exist_ok=True)
            (dest / name).write_text(text, encoding="utf-8")

    def compare(self, repo: str, base: str, head: str) -> list[CommitRow]:
        return [
            CommitRow(sha="m1abcdef", subject="feat: login", author="Ada", date=STAMP)
        ]


@unittest.skipUnless(TestClient, "fastapi is not installed")
class CloneFreeReleaseTest(CloneFreeCase):
    def setUp(self):
        super().setUp()
        self.host = TreeRepository()

    def patches(self) -> list:
        from action_platform.core.context import ReleaseRef
        from action_platform.providers.source.github import SourceGithub

        self.writes = mock.Mock(return_value="c2abcdef")
        self.tagged = mock.Mock()
        self.published = mock.Mock(
            return_value=ReleaseRef(id="1", tag="v1.1.0", url="")
        )
        self.merged = mock.Mock(return_value=MergeRef(number=9, sha="m2abcdef"))
        opened = PullRequestState(
            number=9,
            url="https://github.com/pr/9",
            head="release/1.1.0",
            base="main",
            sha="c2abcdef",
            state="open",
            draft=False,
            checks="success",
            reviews=None,
        )
        self.deleted = mock.Mock()

        return [
            *super().patches(),
            mock.patch.multiple(
                SourceGithub,
                commit_files=self.writes,
                tag_commit=self.tagged,
                create_release=self.published,
                open_pr=mock.Mock(
                    return_value=PRRef(number=9, url="https://github.com/pr/9")
                ),
                merge_rules=mock.Mock(return_value=[]),
                pull_request=mock.Mock(return_value=opened),
                merge_pull_request=self.merged,
                compare=mock.Mock(return_value=[]),
                delete_branch=self.deleted,
            ),
        ]

    def release(self, **body):
        from app.schemas import ReleaseRequest, SourceCredentials
        from app.services.releases import ReleasesService

        request = ReleaseRequest(
            credentials=SourceCredentials(kind="github", token="ghp"), **body
        )

        return ReleasesService(self.registry).release(self.registry_id, request)

    def test_a_release_lands_on_main_through_a_merged_pull_request(self):
        result = self.release(level="minor", dry_run=False)

        self.assertEqual((result["current"], result["next"]), ("1.0.0", "1.1.0"))
        self.assertIn("- login", result["changelog"])
        branch, parent, message, files, *_ = self.writes.call_args.args
        self.assertEqual((branch, parent), ("release/1.1.0", "m1abcdef"))
        self.assertTrue(self.writes.call_args.kwargs.get("create"))
        self.assertEqual(message, "chore(release): 1.1.0")
        self.assertEqual(files["LAST_VERSION"], "1.1.0\n")
        self.assertIn("- login", files["CHANGELOG.md"])
        self.merged.assert_called_once_with("acme/demo", 9, "merge", "c2abcdef")
        self.tagged.assert_called_once_with("v1.1.0", "m2abcdef", "v1.1.0")
        self.deleted.assert_called_once_with("release/1.1.0")
        self.assertEqual(result["pull_request"], "https://github.com/pr/9")
        self.assertIn("wait for its checks to pass", result["steps"])
        self.assertEqual(self.published.call_args.kwargs["tag"], "v1.1.0")
        self.assertFalse(self.path.exists())

    def test_a_preview_writes_nothing(self):
        result = self.release(level="patch", dry_run=True)

        self.assertEqual(result["next"], "1.0.1")
        self.writes.assert_not_called()
        self.tagged.assert_not_called()
        self.assertFalse(self.path.exists())

    def test_the_next_version_comes_from_the_host(self):
        from app.schemas import SourceCredentials
        from app.services.releases import ReleasesService

        found = ReleasesService(self.registry).next_version(
            self.registry_id,
            "patch",
            "feature/7-login",
            None,
            SourceCredentials(kind="github", token="ghp"),
        )

        self.assertEqual(found["branch"], "feature/7-login")
        self.assertTrue(found["prerelease"])
        self.assertFalse(self.path.exists())

    def test_a_branch_the_remote_lacks_is_refused(self):
        from app.core.errors import Invalid

        with self.assertRaises(Invalid):
            self.release(branch="feature/9-gone", dry_run=True)
