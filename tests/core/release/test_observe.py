from pathlib import Path

from action_platform.abc import DeployTarget, ObserveDriver
from action_platform.core.config import Config
from action_platform.core.context import Context, DeployResult
from action_platform.core.observe import (
    MAX_LIMIT,
    MAX_SINCE_MINUTES,
    NO_SOURCE,
    Alert,
    LogLine,
    ObserveError,
    ObserveQuery,
)
from action_platform.core.release.deploy import Deployer
from action_platform.testing.fixtures import TempCase, platform_repo


class Reading(ObserveDriver):
    signals = frozenset({"logs"})

    def __init__(self, stage: str) -> None:
        self.stage = stage
        self.queries: list[ObserveQuery] = []

    def logs(self, query: ObserveQuery) -> list[LogLine]:
        self.queries.append(query)

        return [LogLine(timestamp=1, message=f"hello from {self.stage}")]


class Observed(DeployTarget):
    name = "fake"

    def __init__(self, observes: bool = True) -> None:
        self.observes = observes
        self.driver: Reading | None = None

    def preflight(self, ctx: Context) -> None:
        pass

    def deploy(self, ctx: Context) -> DeployResult:
        return DeployResult(ok=True, target=self.name, version=ctx.next_version)

    def observer(self, ctx: Context) -> ObserveDriver | None:
        if not self.observes:
            return None

        self.driver = Reading(ctx.stage)

        return self.driver


class ObserveTest(TempCase):
    def setUp(self):
        super().setUp()
        self.repo = platform_repo(Path(self.tmp_path))

    def deployer(self, target: DeployTarget) -> Deployer:
        config = Config.from_dict({"scopes": [{"name": "prod", "criticality": "high"}]})
        config._deploy = [target]

        return Deployer(config, self.repo)

    def test_the_driver_the_target_resolves_answers_for_the_scope(self):
        target = Observed()

        found = self.deployer(target).observe("logs", ObserveQuery(), stage="prod")

        self.assertEqual(len(found), 1)
        self.assertEqual(found[0].scope, "prod")
        self.assertEqual(found[0].items[0].message, "hello from prod")

    def test_no_driver_is_an_honest_no_source(self):
        with self.assertRaises(ObserveError) as caught:
            self.deployer(Observed(observes=False)).observe(
                "logs", ObserveQuery(), stage="prod"
            )

        self.assertEqual(str(caught.exception), NO_SOURCE)

    def test_a_signal_the_driver_does_not_read_is_no_source(self):
        target = Observed()

        with self.assertRaises(ObserveError) as caught:
            self.deployer(target).observe("alerts", ObserveQuery(), stage="prod")

        self.assertEqual(str(caught.exception), NO_SOURCE)
        self.assertEqual(target.driver.queries, [])

    def test_an_unknown_signal_is_refused(self):
        with self.assertRaises(ObserveError) as caught:
            self.deployer(Observed()).observe("metrics", ObserveQuery(), stage="prod")

        self.assertIn("unknown signal", str(caught.exception))

    def test_a_target_without_an_observer_has_none(self):
        self.assertIsNone(
            DeployTarget.observer(Observed(), Context(repo_root=self.repo))
        )


class BoundedQueryTest(TempCase):
    def test_the_window_and_the_count_are_capped(self):
        query = ObserveQuery.bounded(since_minutes=10**6, limit=10**6)

        self.assertEqual(query.since_minutes, MAX_SINCE_MINUTES)
        self.assertEqual(query.limit, MAX_LIMIT)

    def test_nonsense_falls_back_to_the_smallest_read(self):
        query = ObserveQuery.bounded(since_minutes=-5, limit=-1, filter="  ", after=0)

        self.assertEqual(query.since_minutes, 1)
        self.assertEqual(query.limit, 1)
        self.assertIsNone(query.filter)
        self.assertIsNone(query.after)

    def test_an_alert_keeps_its_state(self):
        self.assertEqual(Alert(name="errors", state="ALARM").state, "ALARM")
