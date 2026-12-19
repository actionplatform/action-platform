"""app.services.activity.flow — branches, checkout and pull requests on the platform's clone."""

from __future__ import annotations

import subprocess
from unittest import mock

from action_platform.testing.fixtures import git
from tests.support import ApiCase


class FlowTest(ApiCase):
    def test_start_branch_and_checkout(self):
        id = self.add_app()

        res = self.client.post(
            f"/api/apps/{id}/branches",
            json={"kind": "feature", "code": "7", "slug": "login"},
        )
        self.assertEqual(res.status_code, 201, res.text)
        self.assertEqual(
            res.json(),
            {
                "branch": "feature/7-login",
                "base": "main",
                "pushed": True,
                "warning": None,
            },
        )
        self.assertEqual(
            self.client.get(f"/api/apps/{id}").json()["branch"], "feature/7-login"
        )
        self.assertIn("feature/7-login", git(self.repo, "branch", "--list"))

        self.assertFalse(any(self.workspaces.glob("*")))

        self.assertEqual(
            self.client.post(
                f"/api/apps/{id}/checkout", json={"branch": "main"}
            ).json()["branch"],
            "main",
        )
        self.assertEqual(
            self.client.post(
                f"/api/apps/{id}/branches",
                json={"kind": "wip", "code": "1", "push": False},
            ).status_code,
            400,
        )

    def test_start_branch_twice_answers_the_same_branch(self):
        id = self.add_app()
        body = {"kind": "feature", "code": "7", "slug": "login"}

        first = self.client.post(f"/api/apps/{id}/branches", json=body)
        second = self.client.post(f"/api/apps/{id}/branches", json=body)

        self.assertEqual(first.status_code, 201, first.text)
        self.assertEqual(second.status_code, 201, second.text)
        self.assertEqual(second.json(), first.json())
        self.assertTrue(second.json()["pushed"])
        self.assertEqual(
            git(self.repo, "branch", "--list", "feature/7-login").count(
                "feature/7-login"
            ),
            1,
        )

    def test_start_branch_failing_after_the_push_returns_the_branch(self):
        id = self.add_app()

        with mock.patch(
            "app.services.activity.flow.SnapshotService.take",
            side_effect=RuntimeError("snapshot broke"),
        ):
            res = self.client.post(
                f"/api/apps/{id}/branches",
                json={"kind": "feature", "code": "8", "slug": "late"},
            )

        self.assertEqual(res.status_code, 201, res.text)
        body = res.json()
        self.assertEqual(body["branch"], "feature/8-late")
        self.assertTrue(body["pushed"])
        self.assertIn("snapshot broke", body["warning"])
        self.assertIn("feature/8-late", git(self.repo, "branch", "--list"))

    def test_start_branch_with_git_failing_after_the_push_returns_the_branch(self):
        from action_platform.core.flow.local.repository import Repository

        id = self.add_app()
        push = Repository.push_upstream

        def pushed_then_failed(repo, branch, remote="origin"):
            push(repo, branch, remote)

            raise subprocess.CalledProcessError(1, ["git"], "", "lost the answer")

        with mock.patch.object(Repository, "push_upstream", pushed_then_failed):
            res = self.client.post(
                f"/api/apps/{id}/branches",
                json={"kind": "feature", "code": "55", "slug": "late"},
            )

        self.assertEqual(res.status_code, 201, res.text)
        body = res.json()
        self.assertEqual(body["branch"], "feature/55-late")
        self.assertEqual(body["base"], "main")
        self.assertTrue(body["pushed"])
        self.assertIn("after the push", body["warning"])
        self.assertIn("lost the answer", body["warning"])
        self.assertEqual(
            self.client.get(f"/api/apps/{id}").json()["branch"], "feature/55-late"
        )

    def test_start_branch_with_git_failing_before_the_push_says_nothing_was_pushed(
        self,
    ):
        from action_platform.core.flow.local.repository import Repository

        id = self.add_app()
        failure = subprocess.CalledProcessError(1, ["git"], "", "push refused")

        with mock.patch.object(Repository, "push_upstream", side_effect=failure):
            res = self.client.post(
                f"/api/apps/{id}/branches",
                json={"kind": "feature", "code": "56", "slug": "early"},
            )

        self.assertEqual(res.status_code, 502, res.text)
        self.assertIn("nothing was pushed", res.text)
        self.assertIn("push refused", res.text)
        self.assertNotIn("feature/56-early", git(self.repo, "branch", "--list"))

    def test_start_branch_failing_before_the_push_leaves_nothing(self):
        id = self.add_app()

        res = self.client.post(
            f"/api/apps/{id}/branches",
            json={"kind": "wip", "code": "9", "push": False},
        )

        self.assertEqual(res.status_code, 400)
        self.assertNotIn("wip/9", git(self.repo, "branch", "--list"))

    def test_propose_pull_request(self):
        id = self.add_app()
        self.client.post(f"/api/apps/{id}/checkout", json={"branch": "feature/1"})

        res = self.client.get(f"/api/apps/{id}/pull-request")

        self.assertEqual(res.status_code, 200, res.text)
        body = res.json()
        self.assertEqual(body["head"], "feature/1")
        self.assertEqual(body["base"], "main")
        self.assertTrue(
            "feat: add a" in body["title"] or body["commits"] == ["feat: add a"]
        )

    def test_refs_that_look_like_options_are_refused(self):
        id = self.add_app()

        for bad in [
            "--upload-pack=touch /tmp/pwned",
            "-x",
            "a..b",
            "feature/@{1}",
            "x.lock",
            "dir/",
        ]:
            self.assertEqual(
                self.client.post(
                    f"/api/apps/{id}/checkout", json={"branch": bad}
                ).status_code,
                400,
                bad,
            )
            self.assertEqual(
                self.client.post(
                    f"/api/apps/{id}/release", json={"level": "patch", "branch": bad}
                ).status_code,
                400,
                bad,
            )

    def test_pending_edits_block_checkout_and_move_to_a_new_branch(self):
        id = self.add_app()
        content = self.client.get(f"/api/apps/{id}/manifest").json()["content"]
        self.client.put(
            f"/api/apps/{id}/manifest",
            json={"content": content + '\n[deploy]\ntarget = "docker"\n'},
        )
        self.client.post(f"/api/apps/{id}/manifest/export")

        self.assertEqual(
            self.client.post(
                f"/api/apps/{id}/checkout", json={"branch": "feature/1"}
            ).status_code,
            409,
        )
        self.assertEqual(
            self.client.post(
                f"/api/apps/{id}/branches",
                json={"kind": "chore", "code": "9", "push": False},
            ).status_code,
            201,
        )
        self.assertIn(
            "platform.toml", self.client.get(f"/api/apps/{id}/changes").json()["files"]
        )


class ProposeWithoutRemoteAccessTest(ApiCase):
    def test_a_remote_that_cannot_be_reached_is_a_400_with_a_reason(self):
        from app.repositories.workspace.source import get_registry

        id = self.add_app(on_main=False)
        registry = get_registry()
        entry = registry.get(id)
        entry.url = "https://github.com/acme/private.git"
        registry.register(entry)

        res = self.client.get(f"/api/apps/{id}/pull-request")

        self.assertEqual(res.status_code, 502, res.text)
        self.assertIn("clone of demo failed", res.json()["detail"])


class PendingEditsTest(ApiCase):
    def setUp(self):
        super().setUp()
        git(self.repo, "checkout", "-q", "main")
        (self.repo / "notes.txt").write_text(
            "one\ntwo\nthree\nfour\nfive\n", encoding="utf-8"
        )
        git(self.repo, "add", "notes.txt")
        git(self.repo, "commit", "-q", "-m", "docs: add notes")
        self.id = self.add_app()

    def registry(self):
        from app.repositories.workspace.source import get_registry

        return get_registry()

    def edit(self, old: str, new: str) -> None:
        from app.services.workspace import Workspaces

        with Workspaces(self.registry()).scratch(self.id) as (_, root):
            file = root / "notes.txt"
            file.write_text(
                file.read_text(encoding="utf-8").replace(old, new), encoding="utf-8"
            )
            self.registry().drafts.capture(self.id, root)

    def upstream(self, old: str, new: str) -> None:
        file = self.repo / "notes.txt"
        file.write_text(
            file.read_text(encoding="utf-8").replace(old, new), encoding="utf-8"
        )
        git(self.repo, "commit", "-q", "-am", "docs: change notes")

    def checked_out(self) -> str:
        from app.services.workspace import Workspaces

        with Workspaces(self.registry()).scratch(self.id) as (_, root):
            return (root / "notes.txt").read_text(encoding="utf-8")

    def test_start_branch_keeps_pending_edits_on_the_new_branch(self):
        self.edit("two", "TWO")

        res = self.client.post(
            f"/api/apps/{self.id}/branches", json={"kind": "feature", "code": "8"}
        )

        self.assertEqual(res.status_code, 201, res.text)
        self.assertEqual(self.registry().drafts.paths(self.id), ["notes.txt"])
        self.assertEqual(self.checked_out(), "one\nTWO\nthree\nfour\nfive\n")

    def test_pending_edits_merge_onto_commits_made_since(self):
        self.edit("two", "TWO")
        self.upstream("five", "FIVE")

        self.assertEqual(self.checked_out(), "one\nTWO\nthree\nfour\nFIVE\n")

    def test_pending_edits_never_revert_commits_made_since(self):
        self.edit("two", "TWO")
        self.upstream("two", "deux")

        res = self.client.post(
            f"/api/apps/{self.id}/commit",
            json={"message": "docs: notes", "direct": True},
        )

        self.assertEqual(res.status_code, 409, res.text)
        self.assertIn("notes.txt", res.text)
        self.assertIn("deux", (self.repo / "notes.txt").read_text(encoding="utf-8"))
