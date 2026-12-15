import unittest

from action_platform.core.flow.stages import ACTIONS, SUMMARIES, Facts, Stage, assess

SERVED = {a.tool for actions in ACTIONS.values() for a in actions}
WORK = {"branch": "feature/1-login", "default_branch": "main"}
RELEASED = {"branch": "main", "default_branch": "main", "last_release": "v1.0.0"}


class StageTest(unittest.TestCase):
    def stage(self, **facts) -> Stage:
        return assess(Facts(**facts), SERVED).stage

    def test_no_branch_on_the_default_branch(self):
        self.assertEqual(
            self.stage(branch="main", default_branch="main"), Stage.NO_BRANCH
        )

    def test_a_work_branch_without_changes_is_started(self):
        self.assertEqual(self.stage(**WORK, clean=True, ahead=0), Stage.BRANCH_STARTED)

    def test_a_work_branch_with_uncommitted_changes(self):
        self.assertEqual(self.stage(**WORK, clean=False), Stage.BRANCH_WITH_CHANGES)

    def test_a_work_branch_with_commits(self):
        self.assertEqual(
            self.stage(**WORK, clean=True, ahead=2), Stage.BRANCH_WITH_CHANGES
        )

    def test_an_open_pull_request(self):
        self.assertEqual(
            self.stage(**WORK, pull_request=7, pull_request_state="open"),
            Stage.PULL_REQUEST_OPEN,
        )

    def test_a_merge_no_release_followed(self):
        self.assertEqual(
            self.stage(branch="main", default_branch="main", unreleased_merge=True),
            Stage.PULL_REQUEST_MERGED,
        )

    def test_a_release_that_is_not_deployed(self):
        self.assertEqual(self.stage(**RELEASED, deployed=False), Stage.RELEASE_CUT)

    def test_a_release_blocked_for_a_scope(self):
        self.assertEqual(
            self.stage(**RELEASED, deployed=False, blocked=("prod",)),
            Stage.READINESS_BLOCKED,
        )

    def test_a_freeze_that_holds_the_deploy(self):
        self.assertEqual(
            self.stage(**RELEASED, deployed=False, frozen=("holiday",)), Stage.FROZEN
        )

    def test_a_freeze_holds_nothing_when_everything_is_deployed(self):
        self.assertEqual(
            self.stage(**RELEASED, deployed=True, frozen=("holiday",)), Stage.DEPLOYED
        )

    def test_an_approval_request_that_waits(self):
        self.assertEqual(
            self.stage(
                **RELEASED,
                deployed=False,
                frozen=("holiday",),
                waiting=("Deploy 1.0.0",),
            ),
            Stage.WAITING_APPROVAL,
        )

    def test_a_release_that_is_deployed(self):
        self.assertEqual(self.stage(**RELEASED, deployed=True), Stage.DEPLOYED)

    def test_the_other_stages_that_hold_are_listed(self):
        found = assess(
            Facts(**WORK, clean=False, last_release="v1.0.0", deployed=False), SERVED
        )

        self.assertEqual(found.stage, Stage.RELEASE_CUT)
        self.assertEqual(found.also, [Stage.BRANCH_WITH_CHANGES])

    def test_every_stage_has_a_summary_and_actions(self):
        for stage in Stage:
            with self.subTest(stage=stage):
                self.assertTrue(SUMMARIES[stage])
                self.assertTrue(ACTIONS[stage])

                for action in ACTIONS[stage]:
                    self.assertTrue(action.reason)

    def test_only_the_tools_the_server_serves_are_suggested(self):
        found = assess(Facts(branch="main", default_branch="main"), {"branches_start"})

        self.assertEqual([a.tool for a in found.actions], ["branches_start"])


if __name__ == "__main__":
    unittest.main()
