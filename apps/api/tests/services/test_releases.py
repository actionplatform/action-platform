"""app.services.releases — releases from the current or another branch."""

from __future__ import annotations

from action_platform.testing.fixtures import git
from tests.support import ApiCase


def after_the_tag(repo) -> None:
    branch = git(repo, "branch", "--show-current")
    git(repo, "checkout", "-q", "main")
    git(repo, "commit", "-q", "--allow-empty", "-m", "fix: after the tag")
    git(repo, "checkout", "-q", branch)


class ReleaseTest(ApiCase):
    def test_dry_run_from_another_branch(self):
        after_the_tag(self.repo)
        id = self.add_app()

        rc = self.client.post(
            f"/api/apps/{id}/release", json={"level": "minor", "branch": "feature/1"}
        )
        self.assertEqual(rc.status_code, 200, rc.text)
        self.assertEqual(rc.json()["branch"], "feature/1")
        self.assertTrue(rc.json()["prerelease"])
        self.assertTrue(rc.json()["next"].startswith("1.3.0-rc."))

        stable = self.client.post(
            f"/api/apps/{id}/release", json={"level": "minor", "branch": "main"}
        )
        self.assertEqual(stable.status_code, 200, stable.text)
        self.assertEqual(stable.json()["branch"], "main")
        self.assertFalse(stable.json()["prerelease"])
        self.assertEqual(stable.json()["next"], "1.3.0")
        self.assertEqual(self.client.get(f"/api/apps/{id}").json()["branch"], "main")


class CredentialsArriveWithTheRequestTest(ApiCase):
    def test_manifest_with_a_source_host_loads_without_a_token(self):
        from unittest import mock

        with (
            mock.patch.dict(
                "os.environ", {"ACTION_PLATFORM_GITHUB_TOKEN": "", "GH_TOKEN": ""}
            ),
            mock.patch("shutil.which", lambda _: None),
        ):
            after_the_tag(self.repo)
            id = self.add_app()
            res = self.client.post(f"/api/apps/{id}/release", json={"level": "patch"})

        self.assertEqual(res.status_code, 200, res.text)
        self.assertEqual(res.json()["next"], "1.2.4")


class GitIdentityTest(ApiCase):
    def test_release_commits_with_the_request_author_or_the_platform_default(self):
        for key in [
            "GIT_AUTHOR_NAME",
            "GIT_AUTHOR_EMAIL",
            "GIT_COMMITTER_NAME",
            "GIT_COMMITTER_EMAIL",
        ]:
            self.delenv(key)
        git(self.repo, "config", "receive.denyCurrentBranch", "updateInstead")
        id = self.add_app()
        self.patch(
            "action_platform.providers.source.github.SourceGithub.create_release",
            value=lambda *a, **k: None,
        )

        res = self.client.post(
            f"/api/apps/{id}/release",
            json={
                "level": "patch",
                "dry_run": False,
                "branch": "feature/1",
                "credentials": {
                    "kind": "github",
                    "token": "x",
                    "author_name": "Ada",
                    "author_email": "ada@example.com",
                },
            },
        )

        self.assertEqual(res.status_code, 200, res.text)
        self.assertEqual(
            git(self.repo, "log", "-1", "--format=%an <%ae>", "feature/1"),
            "Ada <ada@example.com>",
        )


class ReleasePushTest(ApiCase):
    def test_a_rejected_push_publishes_nothing(self):
        id = self.add_app()
        before = git(self.repo, "rev-parse", "feature/1")
        hook = self.repo / ".git" / "hooks" / "pre-receive"
        hook.write_text("#!/bin/sh\nexit 1\n", encoding="utf-8")
        hook.chmod(0o755)

        res = self.client.post(
            f"/api/apps/{id}/release",
            json={"level": "patch", "dry_run": False, "branch": "feature/1"},
        )

        self.assertEqual(res.status_code, 400, res.text)
        self.assertIn("nothing was published", res.json()["detail"])
        self.assertEqual(git(self.repo, "rev-parse", "feature/1"), before)
        self.assertNotIn("v1.2.4-rc.1", git(self.repo, "tag"))

    def test_the_release_is_cut_from_the_remote_head(self):
        from action_platform.providers.source.github import SourceGithub

        self.patch(SourceGithub, "create_release", lambda *a, **k: None)
        git(self.repo, "config", "receive.denyCurrentBranch", "updateInstead")
        id = self.add_app()
        git(self.repo, "checkout", "-q", "feature/1")
        (self.repo / "b.txt").write_text("b", encoding="utf-8")
        git(self.repo, "add", "b.txt")
        git(self.repo, "commit", "-qm", "feat: add b")
        git(self.repo, "checkout", "-q", "main")

        res = self.client.post(
            f"/api/apps/{id}/release",
            json={"level": "patch", "dry_run": False, "branch": "feature/1"},
        )

        self.assertEqual(res.status_code, 200, res.text)
        self.assertEqual(res.json()["next"], "1.2.4-rc.1")
        self.assertFalse(any(self.workspaces.glob("*")))
        self.assertEqual(
            git(self.repo, "log", "-1", "--format=%s", "feature/1"),
            "chore(release): 1.2.4-rc.1",
        )
        self.assertIn("v1.2.4-rc.1", git(self.repo, "tag"))

    def test_main_is_refused_before_anything_when_its_rules_need_reviews(self):
        from action_platform.providers.source.github import SourceGithub

        self.patch(
            SourceGithub, "merge_rules", lambda *a, **k: ["1 approving review(s)"]
        )
        after_the_tag(self.repo)
        id = self.add_app()
        before = git(self.repo, "rev-parse", "main")

        res = self.client.post(
            f"/api/apps/{id}/release", json={"level": "patch", "dry_run": False}
        )

        self.assertEqual(res.status_code, 400, res.text)
        self.assertIn("1 approving review", res.json()["detail"])
        self.assertEqual(git(self.repo, "rev-parse", "main"), before)
        self.assertNotIn("release/1.2.4", git(self.repo, "branch", "--list"))


def with_develop(repo, tag: str | None = None) -> None:
    git(repo, "checkout", "-q", "-b", "develop", "main")
    git(repo, "commit", "-q", "--allow-empty", "-m", "feat: on develop")

    if tag:
        git(repo, "tag", "-a", tag, "-m", tag)

    git(repo, "checkout", "-q", "main")


class ReleasedCommitTest(ApiCase):
    def test_a_head_already_tagged_is_refused_naming_its_tag(self):
        id = self.add_app()

        res = self.client.post(f"/api/apps/{id}/release", json={"level": "patch"})

        self.assertEqual(res.status_code, 409, res.text)
        detail = res.json()["detail"]
        self.assertEqual(detail["code"], "already_released")
        self.assertTrue(
            detail["detail"].startswith(
                "main is already released at this commit as v1.2.3: nothing new to release. Next: "
            )
        )
        self.assertEqual(
            detail["next_step"],
            "merge a pull request into main, then releases_create(branch='main') again",
        )

    def test_main_with_develop_ahead_points_to_the_promotion(self):
        with_develop(self.repo)
        id = self.add_app()

        res = self.client.post(f"/api/apps/{id}/release", json={"level": "patch"})

        self.assertEqual(res.status_code, 409, res.text)
        step = res.json()["detail"]["next_step"]
        self.assertIn("what waits on develop gets there by a promotion", step)
        self.assertIn("pull_requests_open(base='main')", step)

    def test_develop_already_at_its_rc_points_to_the_promotion(self):
        with_develop(self.repo, "v1.3.0-rc.1")
        id = self.add_app()

        res = self.client.post(
            f"/api/apps/{id}/release", json={"level": "minor", "branch": "develop"}
        )

        self.assertEqual(res.status_code, 409, res.text)
        detail = res.json()["detail"]
        self.assertIn(
            "develop is already released at this commit as v1.3.0-rc.1",
            detail["detail"],
        )
        self.assertTrue(detail["next_step"].startswith("promote develop into main: "))
        self.assertIn("branches_checkout(branch='develop')", detail["next_step"])
        self.assertIn("an rc release does not", detail["next_step"])


class ReleaseNextStepTest(ApiCase):
    def test_an_rc_from_develop_names_the_promotion(self):
        with_develop(self.repo)
        id = self.add_app()

        res = self.client.post(
            f"/api/apps/{id}/release", json={"level": "minor", "branch": "develop"}
        )

        self.assertEqual(res.status_code, 200, res.text)
        self.assertTrue(res.json()["prerelease"])
        self.assertTrue(
            res.json()["next_step"].startswith("promote develop into main: ")
        )

    def test_a_stable_release_names_the_back_merge_when_develop_exists(self):
        after_the_tag(self.repo)
        with_develop(self.repo)
        id = self.add_app()

        res = self.client.post(
            f"/api/apps/{id}/release", json={"level": "patch", "branch": "main"}
        )

        self.assertEqual(res.status_code, 200, res.text)
        self.assertIn(
            "queues the back-merge of main into develop", res.json()["next_step"]
        )

    def test_a_stable_release_without_develop_has_no_next_step(self):
        after_the_tag(self.repo)
        id = self.add_app()

        res = self.client.post(
            f"/api/apps/{id}/release", json={"level": "patch", "branch": "main"}
        )

        self.assertEqual(res.status_code, 200, res.text)
        self.assertIsNone(res.json()["next_step"])
