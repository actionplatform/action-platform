"""action_platform.cli.commands deploy, rollback, release and destroy on a checkout linked to a hosted platform: the platform runs them and applies its freezes and approval policies; an unlinked checkout runs them here."""

from __future__ import annotations

from types import SimpleNamespace

from rich.console import Console

from action_platform.cli.commands import deploy, release
from action_platform.core.context import DeployResult
from action_platform.core.exception import ActionPlatformError
from tests.remote.fake_platform import SERVER, PlatformCase, at


class GovernedCase(PlatformCase):
    def setUp(self) -> None:
        super().setUp()
        at(self, self.repo)
        self.console = Console(record=True, width=200)
        self.patch(deploy, "console", self.console)
        self.patch(release, "console", self.console)
        tool = SimpleNamespace(
            deploy=self.local_deploy,
            rollback=self.local_rollback,
            release=self.local_release,
            destroy=self.local_destroy,
        )
        self.patch(deploy, "_tool", lambda: tool)
        self.patch(release, "project", lambda: tool)

    def local_deploy(self, **kwargs):
        self.local.append("deploy")

        return [DeployResult(target="web", ok=True, version="1.3.0")]

    def local_rollback(self, **kwargs):
        self.local.append("rollback")

    def local_destroy(self, **kwargs):
        self.local.append("destroy")

    def local_release(self, **kwargs):
        self.local.append("release")

        return SimpleNamespace(
            steps=["tag v1.4.0"],
            pull_request=None,
            warnings=[],
            next_version="1.4.0",
        )

    def out(self) -> str:
        return self.console.export_text()


class DeployTest(GovernedCase):
    def test_not_logged_in_deploys_here(self):
        deploy.run(
            app=None,
            skip_gate=None,
            target=None,
            stage="prod",
            dry_run=False,
            version=None,
            reason=None,
        )

        self.assertEqual(self.local, ["deploy"])
        self.assertEqual(self.calls, [])

    def test_logged_in_with_no_matching_app_deploys_here(self):
        self.login()
        self.apps = [{"id": "r9", "name": "x", "url": "https://github.com/a/x.git"}]

        deploy.run(
            app=None,
            skip_gate=None,
            target=None,
            stage="prod",
            dry_run=False,
            version=None,
            reason=None,
        )

        self.assertEqual(self.local, ["deploy"])

    def test_an_app_the_token_does_not_reach_refuses_and_runs_nothing_here(self):
        self.login()
        self.apps = []
        self.known = {"known": True}

        with self.assertRaisesRegex(ActionPlatformError, "token"):
            deploy.run(
                app=None,
                skip_gate=None,
                target=None,
                stage="prod",
                dry_run=False,
                version=None,
                reason=None,
            )

        self.assertEqual(self.local, [])

    def test_a_linked_deploy_runs_on_the_platform(self):
        self.login()

        deploy.run(
            app=None,
            skip_gate=None,
            target="web",
            stage="prod",
            dry_run=False,
            version="1.3.0",
            reason=None,
        )

        self.assertEqual(self.local, [])
        body = self.sent("/projects/-/apps/r1/deploy")[0]
        self.assertEqual(
            body,
            {"stage": "prod", "dry_run": False, "version": "1.3.0", "target": "web"},
        )
        self.assertIn("web ok 1.3.0 https://w", self.out())

    def test_a_linked_dry_run_is_the_platforms_dry_run(self):
        self.login()

        deploy.run(
            app=None,
            skip_gate=None,
            target=None,
            stage="prod",
            dry_run=True,
            version=None,
            reason=None,
        )

        self.assertEqual(self.local, [])
        self.assertTrue(self.sent("/deploy")[0]["dry_run"])

    def test_a_frozen_scope_refuses_with_the_reason(self):
        self.login()
        self.mode = "frozen"

        with self.assertRaisesRegex(ActionPlatformError, "frozen.*Weekend"):
            deploy.run(
                app=None,
                skip_gate=None,
                target=None,
                stage="prod",
                dry_run=False,
                version=None,
                reason=None,
            )

        self.assertEqual(self.local, [])

    def test_a_hotfix_with_a_reason_waits_for_approval(self):
        self.login()
        self.mode = "frozen"

        deploy.run(
            app=None,
            skip_gate=None,
            target=None,
            stage="prod",
            dry_run=False,
            version="1.3.1",
            reason="checkout is down",
        )

        self.assertEqual(self.sent("/deploy")[0]["reason"], "checkout is down")
        self.assertIn("waiting for approval: a1", self.out())
        self.assertEqual(self.local, [])

    def test_an_approval_policy_waits_for_approval(self):
        self.login()
        self.mode = "approval"

        deploy.run(
            app=None,
            skip_gate=None,
            target=None,
            stage="prod",
            dry_run=False,
            version=None,
            reason=None,
        )

        self.assertIn("waiting for approval: a1", self.out())
        self.assertEqual(self.local, [])

    def test_an_unreachable_platform_refuses(self):
        self.login()
        self.apps = ActionPlatformError(f"cannot reach {SERVER}: refused")

        with self.assertRaisesRegex(ActionPlatformError, SERVER):
            deploy.run(
                app=None,
                skip_gate=None,
                target=None,
                stage="prod",
                dry_run=False,
                version=None,
                reason=None,
            )

        self.assertEqual(self.local, [])

    def test_a_platform_that_fails_the_deploy_refuses(self):
        self.login()
        self.mode = "down"

        with self.assertRaisesRegex(ActionPlatformError, SERVER):
            deploy.run(
                app=None,
                skip_gate=None,
                target=None,
                stage="prod",
                dry_run=False,
                version=None,
                reason=None,
            )

        self.assertEqual(self.local, [])


class RollbackTest(GovernedCase):
    def test_not_logged_in_rolls_back_here(self):
        deploy.rollback(
            app=None, to_version="1.2.0", target=None, stage="prod", reason=None
        )

        self.assertEqual(self.local, ["rollback"])

    def test_a_linked_rollback_deploys_the_earlier_release_on_the_platform(self):
        self.login()

        deploy.rollback(
            app=None, to_version=None, target="web", stage="prod", reason=None
        )

        self.assertEqual(self.local, [])
        body = self.sent("/deploy")[0]
        self.assertEqual(body["version"], "v1.2.0")
        self.assertEqual(body["target"], "web")
        self.assertFalse(body["dry_run"])

    def test_a_linked_rollback_without_a_version_needs_target_and_scope(self):
        self.login()

        with self.assertRaisesRegex(ActionPlatformError, "the target and the scope"):
            deploy.rollback(
                app=None, to_version=None, target=None, stage=None, reason=None
            )

        self.assertEqual(self.local, [])

    def test_a_frozen_scope_refuses_the_rollback(self):
        self.login()
        self.mode = "frozen"

        with self.assertRaisesRegex(ActionPlatformError, "frozen"):
            deploy.rollback(
                app=None, to_version="1.2.0", target="web", stage="prod", reason=None
            )

        self.assertEqual(self.local, [])

    def test_a_held_rollback_waits_for_approval(self):
        self.login()
        self.mode = "approval"

        deploy.rollback(
            app=None, to_version="1.2.0", target="web", stage="prod", reason="bad"
        )

        self.assertEqual(self.sent("/deploy")[0]["reason"], "bad")
        self.assertIn("waiting for approval: a1", self.out())
        self.assertEqual(self.local, [])

    def test_an_unreachable_platform_refuses_the_rollback(self):
        self.login()
        self.apps = ActionPlatformError(f"cannot reach {SERVER}: refused")

        with self.assertRaisesRegex(ActionPlatformError, SERVER):
            deploy.rollback(
                app=None, to_version="1.2.0", target=None, stage=None, reason=None
            )

        self.assertEqual(self.local, [])


class ReleaseTest(GovernedCase):
    def test_not_logged_in_releases_here(self):
        release.run(level="patch", dry_run=True, rc=None, component=None)

        self.assertEqual(self.local, ["release"])

    def test_logged_in_with_no_matching_app_releases_here(self):
        self.login()
        self.apps = []

        release.run(level="patch", dry_run=True, rc=None, component=None)

        self.assertEqual(self.local, ["release"])

    def test_an_app_the_token_does_not_reach_refuses_the_release(self):
        self.login()
        self.apps = []
        self.known = {"known": True}

        with self.assertRaisesRegex(ActionPlatformError, "token"):
            release.run(level="patch", dry_run=False, rc=None, component=None)

        self.assertEqual(self.local, [])

    def test_a_linked_release_runs_on_the_platform_from_this_branch(self):
        self.login()

        release.run(level="minor", dry_run=False, rc=None, component="web")

        self.assertEqual(self.local, [])
        body = self.sent("/projects/-/apps/r1/release")[0]
        self.assertEqual(
            body,
            {"level": "minor", "dry_run": False, "branch": "main", "component": "web"},
        )
        self.assertIn("release done: 1.4.0", self.out())

    def test_a_linked_dry_run_is_the_platforms_dry_run(self):
        self.login()

        release.run(level="patch", dry_run=True, rc=None, component=None)

        self.assertTrue(self.sent("/release")[0]["dry_run"])
        self.assertIn("would 1. tag v1.4.0", self.out())
        self.assertEqual(self.local, [])

    def test_a_held_release_waits_for_approval(self):
        self.login()
        self.mode = "approval"

        release.run(level="patch", dry_run=False, rc=None, component=None)

        self.assertIn("waiting for approval: a1", self.out())
        self.assertEqual(self.local, [])

    def test_an_unreachable_platform_refuses_the_release(self):
        self.login()
        self.mode = "down"

        with self.assertRaisesRegex(ActionPlatformError, SERVER):
            release.run(level="patch", dry_run=False, rc=None, component=None)

        self.assertEqual(self.local, [])

    def test_rc_or_stable_is_the_platforms_choice(self):
        self.login()

        with self.assertRaisesRegex(ActionPlatformError, "--rc"):
            release.run(level="patch", dry_run=True, rc=True, component=None)

        self.assertEqual(self.local, [])


class DestroyTest(GovernedCase):
    def destroy(self, stage: str | None = "prod", target: str | None = None) -> None:
        deploy.destroy(app=None, target=target, stage=stage, yes=True)

    def test_not_logged_in_destroys_here(self):
        self.destroy()

        self.assertEqual(self.local, ["destroy"])
        self.assertEqual(self.calls, [])

    def test_logged_in_with_no_matching_app_destroys_here(self):
        self.login()
        self.apps = [{"id": "r9", "name": "x", "url": "https://github.com/a/x.git"}]

        self.destroy()

        self.assertEqual(self.local, ["destroy"])

    def test_an_app_the_token_does_not_reach_refuses_and_tears_nothing_down(self):
        self.login()
        self.apps = []
        self.known = {"known": True}

        with self.assertRaisesRegex(ActionPlatformError, "token"):
            self.destroy()

        self.assertEqual(self.local, [])

    def test_a_linked_destroy_tears_the_scope_down_on_the_platform(self):
        self.login()

        self.destroy(target="web")

        self.assertEqual(self.local, [])
        self.assertEqual(
            self.sent("/projects/p1/apps/d1/scopes/prod/destroy"), [{"target": "web"}]
        )
        self.assertIn("prod torn down on " + SERVER, self.out())

    def test_a_linked_destroy_without_a_target_tears_every_target_down(self):
        self.login()

        self.destroy()

        self.assertEqual(self.sent("/scopes/prod/destroy"), [{}])

    def test_a_linked_destroy_names_the_scope(self):
        self.login()

        with self.assertRaisesRegex(ActionPlatformError, "--scope"):
            self.destroy(stage=None)

        self.assertEqual(self.local, [])
        self.assertEqual(self.sent("/destroy"), [])

    def test_a_frozen_scope_refuses(self):
        self.login()
        self.mode = "frozen"

        with self.assertRaisesRegex(
            ActionPlatformError, "refused the destroy.*Weekend"
        ):
            self.destroy()

        self.assertEqual(self.local, [])

    def test_a_role_without_the_permission_is_refused(self):
        self.login()
        self.mode = "forbidden"

        with self.assertRaisesRegex(ActionPlatformError, "lacks project.manage"):
            self.destroy()

        self.assertEqual(self.local, [])

    def test_an_unreachable_platform_refuses(self):
        self.login()
        self.apps = ActionPlatformError(f"cannot reach {SERVER}: refused")

        with self.assertRaisesRegex(ActionPlatformError, "destroy go through it"):
            self.destroy()

        self.assertEqual(self.local, [])

    def test_a_platform_that_cannot_say_whether_the_app_is_known_refuses(self):
        self.login()
        self.apps = []
        self.known = ActionPlatformError(f"cannot reach {SERVER}: refused")

        with self.assertRaisesRegex(ActionPlatformError, SERVER):
            self.destroy()

        self.assertEqual(self.local, [])

    def test_a_platform_down_during_the_destroy_refuses(self):
        self.login()
        self.mode = "down"

        with self.assertRaisesRegex(ActionPlatformError, SERVER):
            self.destroy()

        self.assertEqual(self.local, [])

    def test_a_platform_that_fails_the_destroy_ran_nothing_here(self):
        self.login()
        self.mode = "failed"

        with self.assertRaisesRegex(ActionPlatformError, "nothing ran on this machine"):
            self.destroy()

        self.assertEqual(self.local, [])

    def test_the_confirmation_comes_after_the_link_is_known(self):
        self.login()
        self.apps = []
        self.known = {"known": True}
        self.patch(deploy.typer, "confirm", lambda *a, **k: self.fail("asked"))

        with self.assertRaisesRegex(ActionPlatformError, "token"):
            deploy.destroy(app=None, target=None, stage="prod", yes=False)

    def test_a_missing_scope_is_refused_before_the_confirmation(self):
        self.login()
        self.patch(deploy.typer, "confirm", lambda *a, **k: self.fail("asked"))

        with self.assertRaisesRegex(ActionPlatformError, "--scope"):
            deploy.destroy(app=None, target=None, stage=None, yes=False)
