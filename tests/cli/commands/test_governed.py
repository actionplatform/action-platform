"""action_platform.cli.commands deploy, rollback and release on a checkout linked to a hosted platform: the platform runs them and applies its freezes and approval policies; an unlinked checkout runs them here."""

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
        )
        self.patch(deploy, "_tool", lambda: tool)
        self.patch(release, "project", lambda: tool)

    def local_deploy(self, **kwargs):
        self.local.append("deploy")

        return [DeployResult(target="web", ok=True, version="1.3.0")]

    def local_rollback(self, **kwargs):
        self.local.append("rollback")

    def local_release(self, **kwargs):
        self.local.append("release")

        return SimpleNamespace(
            steps=["tag v1.4.0"], pull_request=None, next_version="1.4.0"
        )

    def out(self) -> str:
        return self.console.export_text()


class DeployTest(GovernedCase):
    def test_not_logged_in_deploys_here(self):
        deploy.run(target=None, stage="prod", dry_run=False, version=None, reason=None)

        self.assertEqual(self.local, ["deploy"])
        self.assertEqual(self.calls, [])

    def test_logged_in_with_no_matching_app_deploys_here(self):
        self.login()
        self.apps = [{"id": "r9", "name": "x", "url": "https://github.com/a/x.git"}]

        deploy.run(target=None, stage="prod", dry_run=False, version=None, reason=None)

        self.assertEqual(self.local, ["deploy"])

    def test_an_app_the_token_does_not_reach_refuses_and_runs_nothing_here(self):
        self.login()
        self.apps = []
        self.known = {"known": True}

        with self.assertRaisesRegex(ActionPlatformError, "token"):
            deploy.run(
                target=None, stage="prod", dry_run=False, version=None, reason=None
            )

        self.assertEqual(self.local, [])

    def test_a_linked_deploy_runs_on_the_platform(self):
        self.login()

        deploy.run(
            target="web", stage="prod", dry_run=False, version="1.3.0", reason=None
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

        deploy.run(target=None, stage="prod", dry_run=True, version=None, reason=None)

        self.assertEqual(self.local, [])
        self.assertTrue(self.sent("/deploy")[0]["dry_run"])

    def test_a_frozen_scope_refuses_with_the_reason(self):
        self.login()
        self.mode = "frozen"

        with self.assertRaisesRegex(ActionPlatformError, "frozen.*Weekend"):
            deploy.run(
                target=None, stage="prod", dry_run=False, version=None, reason=None
            )

        self.assertEqual(self.local, [])

    def test_a_hotfix_with_a_reason_waits_for_approval(self):
        self.login()
        self.mode = "frozen"

        deploy.run(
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

        deploy.run(target=None, stage="prod", dry_run=False, version=None, reason=None)

        self.assertIn("waiting for approval: a1", self.out())
        self.assertEqual(self.local, [])

    def test_an_unreachable_platform_refuses(self):
        self.login()
        self.apps = ActionPlatformError(f"cannot reach {SERVER}: refused")

        with self.assertRaisesRegex(ActionPlatformError, SERVER):
            deploy.run(
                target=None, stage="prod", dry_run=False, version=None, reason=None
            )

        self.assertEqual(self.local, [])

    def test_a_platform_that_fails_the_deploy_refuses(self):
        self.login()
        self.mode = "down"

        with self.assertRaisesRegex(ActionPlatformError, SERVER):
            deploy.run(
                target=None, stage="prod", dry_run=False, version=None, reason=None
            )

        self.assertEqual(self.local, [])


class RollbackTest(GovernedCase):
    def test_not_logged_in_rolls_back_here(self):
        deploy.rollback(to_version="1.2.0", target=None, stage="prod", reason=None)

        self.assertEqual(self.local, ["rollback"])

    def test_a_linked_rollback_deploys_the_earlier_release_on_the_platform(self):
        self.login()

        deploy.rollback(to_version=None, target="web", stage="prod", reason=None)

        self.assertEqual(self.local, [])
        body = self.sent("/deploy")[0]
        self.assertEqual(body["version"], "v1.2.0")
        self.assertEqual(body["target"], "web")
        self.assertFalse(body["dry_run"])

    def test_a_linked_rollback_without_a_version_needs_target_and_scope(self):
        self.login()

        with self.assertRaisesRegex(ActionPlatformError, "the target and the scope"):
            deploy.rollback(to_version=None, target=None, stage=None, reason=None)

        self.assertEqual(self.local, [])

    def test_a_frozen_scope_refuses_the_rollback(self):
        self.login()
        self.mode = "frozen"

        with self.assertRaisesRegex(ActionPlatformError, "frozen"):
            deploy.rollback(to_version="1.2.0", target="web", stage="prod", reason=None)

        self.assertEqual(self.local, [])

    def test_a_held_rollback_waits_for_approval(self):
        self.login()
        self.mode = "approval"

        deploy.rollback(to_version="1.2.0", target="web", stage="prod", reason="bad")

        self.assertEqual(self.sent("/deploy")[0]["reason"], "bad")
        self.assertIn("waiting for approval: a1", self.out())
        self.assertEqual(self.local, [])

    def test_an_unreachable_platform_refuses_the_rollback(self):
        self.login()
        self.apps = ActionPlatformError(f"cannot reach {SERVER}: refused")

        with self.assertRaisesRegex(ActionPlatformError, SERVER):
            deploy.rollback(to_version="1.2.0", target=None, stage=None, reason=None)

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
