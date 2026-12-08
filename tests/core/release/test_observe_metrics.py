from pathlib import Path

from action_platform.abc import DeployTarget, ObserveDriver
from action_platform.core.config import Config
from action_platform.core.context import Context, DeployResult
from action_platform.core.observe import (
    NO_SOURCE,
    MetricPoint,
    MetricSeries,
    ObserveError,
    ObserveQuery,
    metric_of,
)
from action_platform.core.release.deploy import Deployer
from action_platform.testing.fixtures import TempCase, platform_repo


class Measuring(ObserveDriver):
    signals = frozenset({"metrics"})

    def metrics(self, query: ObserveQuery) -> list[MetricSeries]:
        return [MetricSeries(query.metric, "percent", [MetricPoint(1, 12.5)])]


class Target(DeployTarget):
    name = "fake"

    def __init__(self, driver: ObserveDriver | None) -> None:
        self.driver = driver

    def preflight(self, ctx: Context) -> None:
        pass

    def deploy(self, ctx: Context) -> DeployResult:
        return DeployResult(ok=True, target=self.name, version=ctx.next_version)

    def observer(self, ctx: Context) -> ObserveDriver | None:
        return self.driver


class MetricsTest(TempCase):
    def setUp(self):
        super().setUp()
        self.repo = platform_repo(Path(self.tmp_path))

    def deployer(self, target: DeployTarget) -> Deployer:
        config = Config.from_dict({"scopes": [{"name": "prod", "criticality": "high"}]})
        config._deploy = [target]

        return Deployer(config, self.repo)

    def test_the_series_of_the_metric_come_back_per_target(self):
        found = self.deployer(Target(Measuring())).observe(
            "metrics", ObserveQuery(metric="cpu"), stage="prod"
        )

        self.assertEqual(found[0].target, "fake")
        self.assertEqual(found[0].items[0].name, "cpu")
        self.assertEqual(found[0].items[0].points, [MetricPoint(1, 12.5)])

    def test_a_driver_that_does_not_read_metrics_is_not_asked(self):
        class LogsOnly(Measuring):
            signals = frozenset({"logs"})

        with self.assertRaises(ObserveError) as caught:
            self.deployer(Target(LogsOnly())).observe(
                "metrics", ObserveQuery(metric="cpu"), stage="prod"
            )

        self.assertEqual(str(caught.exception), NO_SOURCE)

    def test_no_driver_is_the_standard_no_source(self):
        with self.assertRaises(ObserveError) as caught:
            self.deployer(Target(None)).observe(
                "metrics", ObserveQuery(metric="cpu"), stage="prod"
            )

        self.assertEqual(str(caught.exception), NO_SOURCE)

    def test_an_unknown_or_missing_metric_is_refused_before_any_read(self):
        for query in (ObserveQuery(metric="disk"), ObserveQuery()):
            with self.assertRaises(ObserveError) as caught:
                self.deployer(Target(Measuring())).observe(
                    "metrics", query, stage="prod"
                )

            self.assertIn("unknown metric", str(caught.exception))

    def test_the_metric_is_carried_by_the_bounded_query(self):
        self.assertEqual(ObserveQuery.bounded(metric=" cpu ").metric, "cpu")
        self.assertIsNone(ObserveQuery.bounded().metric)
        self.assertEqual(metric_of("latency"), "latency")
