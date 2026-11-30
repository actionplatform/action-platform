import unittest
from pathlib import Path

from action_platform.core.config import Config
from action_platform.core.exception import ConfigError, DeployError
from action_platform.core.release.deploy import Deployer
from action_platform.core.release.readiness import Readiness
from action_platform.core.rollout import (
    STRATEGIES,
    OperationResult,
    catalog,
    needless,
    plan_for,
    serves_alone,
    strategy,
    strategy_check,
    support,
    validate_safety,
)
from action_platform.testing.fixtures import TempCase, platform_repo
from action_platform.testing.operations import (
    MockOperations,
    MockTarget,
    contract_problems,
    operation_context,
)


def kinds(steps) -> list[str]:
    return [s.kind for s in steps]


class PlanTest(unittest.TestCase):
    def test_recreate_is_deploy_then_retire(self):
        self.assertEqual(
            kinds(strategy("recreate").plan({})), ["deploy_new", "retire_old"]
        )
        self.assertEqual(strategy(None).id, "recreate")

    def test_rolling_replaces_in_batches_with_pauses_between(self):
        steps = strategy("rolling").plan({"batch_percent": 40, "pause_seconds": 10})

        self.assertEqual(
            [(s.kind, s.params.get("upto") or s.params.get("seconds")) for s in steps],
            [
                ("replace", 40),
                ("pause", 10),
                ("replace", 80),
                ("pause", 10),
                ("replace", 100),
            ],
        )

    def test_rolling_without_pause_has_no_pause_steps(self):
        steps = strategy("rolling").plan({"batch_percent": 50, "pause_seconds": 0})

        self.assertEqual(kinds(steps), ["replace", "replace"])

    def test_blue_green(self):
        steps = strategy("blue_green").plan({"keep_old_seconds": 30, "block_size": 100})

        self.assertEqual(
            kinds(steps),
            ["deploy_new", "health", "shift", "pause", "pause", "retire_old"],
        )
        self.assertEqual(steps[0].params, {"weight": 0})
        self.assertEqual(steps[2].params, {"weight": 100})
        self.assertEqual([s.params["seconds"] for s in steps[3:5]], [300, 30])

    def test_blue_green_defaults_move_ten_percent_every_sixty_seconds(self):
        steps = [s.as_dict() for s in strategy("blue_green").plan(None)]
        swap = [
            {"kind": "pause", "params": {"seconds": 60, "reason": "swap"}},
            {"kind": "health", "params": {}},
        ]

        self.assertEqual(
            steps,
            [
                {"kind": "deploy_new", "params": {"weight": 0}},
                {"kind": "health", "params": {}},
                *(
                    step
                    for weight in range(10, 100, 10)
                    for step in (
                        {"kind": "shift", "params": {"weight": weight}},
                        *swap,
                    )
                ),
                {"kind": "shift", "params": {"weight": 100}},
                {"kind": "pause", "params": {"seconds": 300, "reason": "bake"}},
                {"kind": "retire_old", "params": {}},
            ],
        )
        self.assertEqual(
            strategy("blue_green").validate(None),
            {
                "bake_seconds": 300,
                "keep_old_seconds": 0,
                "block_size": 10,
                "swap_interval_seconds": 60,
                "monitored": True,
                "max_failures": 0,
            },
        )

    def test_blue_green_explicit_block_and_interval_override_the_defaults(self):
        config = strategy("blue_green").validate(
            {"block_size": 100, "swap_interval_seconds": 0}
        )

        self.assertEqual(
            (config["block_size"], config["swap_interval_seconds"]), (100, 0)
        )
        self.assertEqual(
            kinds(strategy("blue_green").plan(config)),
            ["deploy_new", "health", "shift", "pause", "retire_old"],
        )

    def test_blue_green_moves_traffic_in_blocks_checking_between_swaps(self):
        steps = strategy("blue_green").plan(
            {"bake_seconds": 0, "block_size": 40, "swap_interval_seconds": 10}
        )

        self.assertEqual(
            [
                (s.kind, s.params.get("weight") or s.params.get("seconds"))
                for s in steps
            ],
            [
                ("deploy_new", None),
                ("health", None),
                ("shift", 40),
                ("pause", 10),
                ("health", None),
                ("shift", 80),
                ("pause", 10),
                ("health", None),
                ("shift", 100),
                ("retire_old", None),
            ],
        )
        self.assertEqual(steps[3].params["reason"], "swap")

    def test_blue_green_unmonitored_checks_health_only_before_the_first_swap(self):
        steps = strategy("blue_green").plan(
            {
                "bake_seconds": 0,
                "block_size": 50,
                "swap_interval_seconds": 0,
                "monitored": False,
            }
        )

        self.assertEqual(
            kinds(steps), ["deploy_new", "health", "shift", "shift", "retire_old"]
        )
        self.assertEqual([s.params["weight"] for s in steps[2:4]], [50, 100])

    def test_canary_default_steps(self):
        steps = strategy("canary").plan(None)

        self.assertEqual(
            [s.params["weight"] for s in steps if s.kind == "shift"], [5, 25, 50, 100]
        )
        self.assertEqual(
            kinds(steps)[:5], ["deploy_new", "shift", "pause", "health", "shift"]
        )
        self.assertEqual(kinds(steps)[-3:], ["shift", "health", "retire_old"])

    def test_shadow_never_promotes(self):
        steps = strategy("shadow").plan({"duration_seconds": 60})

        self.assertEqual(
            kinds(steps),
            ["deploy_new", "mirror", "pause", "health", "mirror", "retire_old"],
        )
        self.assertNotIn("shift", kinds(steps))
        self.assertEqual(steps[-1].params, {"retire": "new"})

    def test_manual_approval_waits_before_the_first_traffic_step(self):
        canary = strategy("canary").plan(None, {"manual_approval": True})
        recreate = strategy("recreate").plan({}, {"manual_approval": True})
        rolling = strategy("rolling").plan({}, {"manual_approval": True})

        self.assertEqual(kinds(canary)[:3], ["deploy_new", "approval", "shift"])
        self.assertEqual(kinds(recreate), ["approval", "deploy_new", "retire_old"])
        self.assertEqual(kinds(rolling)[0], "approval")

    def test_bake_waits_before_the_old_version_is_retired(self):
        steps = strategy("recreate").plan({}, {"bake_seconds": 45})

        self.assertEqual(kinds(steps), ["deploy_new", "pause", "retire_old"])
        self.assertEqual(steps[1].params, {"seconds": 45, "reason": "bake"})

    def test_configs_are_validated(self):
        for name, config in (
            ("rolling", {"batch_percent": 0}),
            ("rolling", {"batch_percent": 101}),
            ("rolling", {"batch": 5}),
            ("blue_green", {"block_size": 0}),
            ("blue_green", {"block_size": 101}),
            ("blue_green", {"swap_interval_seconds": -1}),
            ("blue_green", {"monitored": "yes"}),
            ("blue_green", {"max_failures": -1}),
            ("canary", {"steps": []}),
            ("canary", {"steps": [{"weight": 50, "pause_seconds": 1}]}),
            ("canary", {"steps": [{"weight": 101, "pause_seconds": 1}]}),
            ("shadow", {"duration_seconds": "long"}),
            ("recreate", {"x": 1}),
        ):
            with (
                self.subTest(name=name, config=config),
                self.assertRaises(ConfigError),
            ):
                strategy(name).validate(config)

        with self.assertRaises(ConfigError):
            strategy("teleport")

        with self.assertRaises(ConfigError):
            validate_safety({"auto_rollback": "yes"})

    def test_defaults_are_filled_in(self):
        self.assertEqual(
            strategy("rolling").validate(None),
            {"batch_percent": 25, "pause_seconds": 60},
        )
        self.assertEqual(
            validate_safety(None),
            {
                "auto_rollback": True,
                "manual_approval": False,
                "skip_approval_on_first_deploy": False,
                "bake_seconds": 0,
            },
        )

    def test_the_catalog_serves_every_strategy_with_its_schema_and_needs(self):
        found = catalog()

        self.assertEqual(
            [s["id"] for s in found["strategies"]],
            ["recreate", "rolling", "blue_green", "canary", "shadow"],
        )
        self.assertEqual(found["strategies"][0]["needs"], [])
        self.assertIn("auto_rollback", found["safety_schema"]["properties"])
        blue_green = found["strategies"][2]["config_schema"]["properties"]
        self.assertEqual(
            {k: blue_green[k].get("title") for k in blue_green},
            {
                "bake_seconds": None,
                "keep_old_seconds": None,
                "block_size": "Block size (%)",
                "swap_interval_seconds": "Swap interval (seconds)",
                "monitored": "Monitored",
                "max_failures": "Max failures",
            },
        )
        self.assertEqual(
            blue_green["block_size"],
            {
                "type": "integer",
                "minimum": 1,
                "maximum": 100,
                "default": 10,
                "title": "Block size (%)",
                "description": "Share of traffic moved per swap; 100 moves it all at once.",
            },
        )


class SupportTest(unittest.TestCase):
    def test_a_target_without_operations_runs_recreate_only(self):
        target = MockTarget()

        self.assertEqual(
            {id: support(target, id).supported for id in STRATEGIES},
            {
                "recreate": True,
                "rolling": False,
                "blue_green": False,
                "canary": False,
                "shadow": False,
            },
        )
        self.assertIn("replace", support(target, "rolling").reason)

    def test_the_missing_operations_are_named(self):
        target = MockTarget(MockOperations({"deploy_new", "shift", "retire_old"}))
        found = support(target, "canary")

        self.assertFalse(found.supported)
        self.assertEqual(found.missing, ("health",))

    def test_a_native_strategy_is_supported_and_planned_as_one_step(self):
        target = MockTarget(MockOperations(set(), native={"canary"}))

        self.assertTrue(support(target, "canary").native)
        steps = plan_for(target, "canary", None, {"manual_approval": True})

        self.assertEqual(kinds(steps), ["approval", "native"])
        self.assertEqual(steps[1].params["strategy"], "canary")

    def test_planning_an_unsupported_strategy_is_refused(self):
        with self.assertRaises(DeployError):
            plan_for(MockTarget(), "blue_green")

    def test_strategy_check(self):
        ok = strategy_check([MockTarget(MockOperations())], "shadow")
        refused = strategy_check([MockTarget()], "shadow")

        self.assertTrue(ok.ok)
        self.assertFalse(refused.ok)
        self.assertIn("mirror", refused.detail)


class ContractTest(unittest.TestCase):
    def test_the_mock_operations_hold_the_contract(self):
        self.assertEqual(contract_problems(MockOperations(), operation_context()), [])
        self.assertEqual(
            contract_problems(MockOperations({"health"}), operation_context()), []
        )

    def test_a_raising_or_lying_target_is_reported(self):
        class Bad(MockOperations):
            def shift(self, ctx):
                raise RuntimeError("boom")

            def mirror(self, ctx):
                return OperationResult(True)

        problems = contract_problems(Bad({"health", "teleport"}), operation_context())

        self.assertTrue(any("teleport" in p for p in problems))
        self.assertTrue(any(p.startswith("shift raised") for p in problems))
        self.assertTrue(
            any(p.startswith("mirror is not in supports") for p in problems)
        )


def alone_traffic(current_version=None, new_percent=100) -> OperationResult:
    return OperationResult(
        True,
        "deployed",
        "1",
        {
            "traffic": {
                "current_version": current_version,
                "new_version": "1",
                "current_percent": 100 - new_percent if current_version else 0,
                "new_percent": new_percent,
            }
        },
    )


class ServesAloneTest(unittest.TestCase):
    def test_a_step_aimed_below_all_traffic_that_left_no_version_beside_the_new_one(
        self,
    ):
        self.assertTrue(serves_alone("deploy_new", {"weight": 0}, alone_traffic()))
        self.assertTrue(serves_alone("shift", {"weight": 5}, alone_traffic()))
        self.assertTrue(serves_alone("replace", {"upto": 25}, alone_traffic()))
        self.assertTrue(
            serves_alone(
                "deploy_new",
                {"weight": 0},
                OperationResult(True, "first", data={"first_deploy": True}),
            )
        )

    def test_a_split_with_a_current_version_or_a_step_aimed_at_all_traffic_is_not(self):
        self.assertFalse(
            serves_alone("deploy_new", {"weight": 0}, alone_traffic("1", 0))
        )
        self.assertFalse(serves_alone("shift", {"weight": 100}, alone_traffic()))
        self.assertFalse(serves_alone("deploy_new", {"weight": 100}, alone_traffic()))
        self.assertFalse(serves_alone("health", {}, alone_traffic()))
        self.assertFalse(
            serves_alone("deploy_new", {"weight": 0}, OperationResult(True, "done"))
        )
        self.assertFalse(
            serves_alone(
                "deploy_new",
                {"weight": 0},
                OperationResult(False, "failed", data={"first_deploy": True}),
            )
        )

    def test_needless_picks_the_steps_that_move_traffic_or_retire(self):
        plan = strategy("canary").plan(None)[1:]
        left = [s.kind for s in plan]
        skipped = needless(left)

        self.assertEqual(
            {k for i, k in enumerate(left) if i not in skipped}, {"pause", "health"}
        )
        self.assertEqual(
            {k for i, k in enumerate(left) if i in skipped},
            {"shift", "replace", "retire_old"} & set(left),
        )
        self.assertEqual(needless(["approval", "health", "shift"]), [2])


class StrategyReadinessTest(TempCase):
    def setUp(self):
        super().setUp()
        self.repo = platform_repo(Path(self.tmp_path))

    def check(self, target, strategy=None):
        config = Config.from_dict({"scopes": [{"name": "dev", "criticality": "test"}]})
        config._deploy = [target]
        found = Readiness(config, self.repo, Deployer(config, self.repo)).check(
            "dev", version="1.2.3", strategy=strategy
        )

        return {c.id: c for c in found}

    def test_an_unsupported_strategy_blocks(self):
        checks = self.check(MockTarget(), "canary")

        self.assertFalse(checks["deploy.strategy"].ok)
        self.assertTrue(checks["deploy.strategy"].blocking)
        self.assertIn("deploy_new", checks["deploy.strategy"].detail)

    def test_a_supported_strategy_passes_and_none_adds_no_check(self):
        self.assertTrue(
            self.check(MockTarget(MockOperations()), "canary")["deploy.strategy"].ok
        )
        self.assertNotIn("deploy.strategy", self.check(MockTarget()))
