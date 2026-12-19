"""A deploy ships a release: it names a version or takes the tag HEAD sits on, checks the tag out for the duration, and puts the branch back."""

from pathlib import Path

from action_platform.abc import DeployTarget
from action_platform.core.config import Config
from action_platform.core.context import Context, DeployResult, Diagnosis
from action_platform.core.exception import ConfigError, DeployError, NotRunHere
from action_platform.core.release.deploy import Deployer
from action_platform.testing.fixtures import TempCase, git, platform_repo

SYNC = "; once its pipeline ran, sync the deployments: `deployments list --sync`, or deployments_list(sync=true)"


class Recording(DeployTarget):
    name = "fake"

    def __init__(self) -> None:
        self.seen: list[tuple[str, str, str]] = []

    def preflight(self, ctx: Context) -> None:
        self.seen.append(
            (
                "preflight",
                ctx.next_version,
                git(ctx.repo_root, "rev-parse", "--abbrev-ref", "HEAD"),
            )
        )

    def deploy(self, ctx: Context) -> DeployResult:
        self.seen.append(
            (
                "deploy",
                ctx.next_version,
                (ctx.repo_root / "a.txt").exists() and "feature" or "tag",
            )
        )

        return DeployResult(ok=True, target=self.name, version=ctx.next_version)

    def rollback(self, ctx: Context, to_version: str | None = None) -> None:
        pass

    def diagnose(self, ctx: Context) -> Diagnosis:
        return Diagnosis(ok=True, target=self.name, status="ok")

    def delete(self, ctx: Context) -> None:
        pass


class Covering(Recording):
    def covers(self, ctx: Context) -> list[str]:
        return ["dev", "worker"] if ctx.stage == "prod" else []


class DeployShipsAReleaseTest(TempCase):
    def setUp(self):
        super().setUp()
        self.repo = platform_repo(Path(self.tmp_path))
        self.target = Recording()
        config = Config.from_dict(
            {
                "scopes": [
                    {"name": "dev", "criticality": "test"},
                    {"name": "prod", "criticality": "high"},
                ]
            }
        )
        config._deploy = [self.target]
        self.deployer = Deployer(config, self.repo)

    def test_a_named_version_is_checked_out_and_the_branch_comes_back(self):
        results = self.deployer.deploy(version="1.2.3", stage="prod")

        self.assertEqual(results[0].version, "1.2.3")
        self.assertEqual(self.target.seen[0], ("preflight", "1.2.3", "HEAD"))
        self.assertEqual(self.target.seen[1][2], "tag")
        self.assertEqual(
            git(self.repo, "rev-parse", "--abbrev-ref", "HEAD"), "feature/1"
        )
        self.assertTrue((self.repo / "a.txt").exists())

    def test_head_off_a_tag_is_refused_without_a_version(self):
        with self.assertRaises(DeployError) as caught:
            self.deployer.deploy(stage="prod")

        self.assertIn("ships a release", str(caught.exception))
        self.assertEqual(self.target.seen, [])

    def test_head_on_a_tag_deploys_that_tag(self):
        git(self.repo, "checkout", "-q", "v1.2.3")

        results = self.deployer.deploy(dry_run=True, stage="prod")

        self.assertEqual(results[0].version, "1.2.3")

    def test_an_unknown_version_names_the_tags_that_exist(self):
        with self.assertRaises(DeployError) as caught:
            self.deployer.deploy(version="9.9.9", stage="prod")

        self.assertIn("v1.2.3", str(caught.exception))

    def test_no_scope_no_deploy(self):
        config = Config()
        config._deploy = [self.target]

        with self.assertRaises(ConfigError) as caught:
            Deployer(config, self.repo).deploy(version="1.2.3", stage="prod")

        self.assertIn("no scope named 'prod'", str(caught.exception))
        self.assertEqual(self.target.seen, [])


class ObservedTargetsAreNeverRunTest(TempCase):
    def setUp(self):
        super().setUp()
        self.repo = platform_repo(Path(self.tmp_path))

    def deployer(self, targets: list[dict]) -> Deployer:
        return Deployer(
            Config.from_dict(
                {
                    "scopes": [{"name": "prod", "criticality": "high"}],
                    "deploy": {"targets": targets},
                }
            ),
            self.repo,
        )

    def test_a_deploy_to_jenkins_targets_names_the_executor(self):
        deployer = self.deployer(
            [
                {
                    "name": "app-prod",
                    "kind": "docker",
                    "run_by": "jenkins",
                    "job": "team/app-prod",
                    "image": "ghcr.io/acme/app",
                }
            ]
        )

        with self.assertRaises(DeployError) as caught:
            deployer.deploy(version="1.2.3", stage="prod")

        self.assertEqual(
            str(caught.exception),
            "app-prod is deployed by jenkins; the platform records it, it does not run it"
            + SYNC,
        )

    def test_a_deploy_to_an_observed_scope_names_the_scope_that_publishes_it(self):
        deployer = self.deployer(
            [
                {
                    "name": "lambda-prod",
                    "kind": "docker",
                    "run_by": "jenkins",
                    "observe": False,
                    "job": "team/app-prod",
                    "version_parameter": "RELEASE_TAG",
                    "image": "ghcr.io/acme/app",
                    "stages": ["prod-lambda"],
                },
                {
                    "name": "danfe-prod",
                    "kind": "docker",
                    "run_by": "jenkins",
                    "job": "team/app-prod",
                    "image": "ghcr.io/acme/danfe",
                    "stages": ["prod"],
                },
            ]
        )

        with self.assertRaises(NotRunHere) as caught:
            deployer.targets(stage="prod")

        self.assertEqual(
            str(caught.exception),
            "danfe-prod is deployed by jenkins; the platform records it, it does not run it:"
            " team/app-prod publishes it, run by the platform as lambda-prod on prod-lambda"
            " — deploy that scope instead" + SYNC,
        )

    def test_an_observed_ci_target_is_not_dispatched(self):
        deployer = self.deployer(
            [
                {
                    "kind": "pypi",
                    "run_by": "github_actions",
                    "observe": True,
                    "package": "x",
                }
            ]
        )

        self.assertEqual(deployer.runnable(stage="prod"), [])
        self.assertEqual([t.name for t in deployer.observed(stage="prod")], ["pypi"])

        with self.assertRaises(DeployError) as caught:
            deployer.targets(stage="prod")

        self.assertIn("deployed by github_actions", str(caught.exception))

    def test_without_any_target_the_old_message_stays(self):
        with self.assertRaises(DeployError) as caught:
            self.deployer([]).targets(stage="prod")

        self.assertIn("no deploy target configured", str(caught.exception))


class OnlyTheChosenTargetsAreBuiltTest(TempCase):
    def setUp(self):
        super().setUp()
        self.repo = platform_repo(Path(self.tmp_path))
        self.deployer = Deployer(
            Config.from_dict(
                {
                    "scopes": [
                        {"name": "dev", "criticality": "test"},
                        {"name": "prod", "criticality": "high"},
                    ],
                    "deploy": {
                        "targets": [
                            {
                                "name": "lambda-dev",
                                "kind": "lambda-of-a-plugin",
                                "run_by": "jenkins",
                                "observe": False,
                                "job": "team/lambda",
                                "version_parameter": "RELEASE_TAG",
                                "stages": ["dev"],
                            },
                            {
                                "name": "broken-prod",
                                "kind": "nowhere",
                                "stages": ["prod"],
                            },
                            {
                                "name": "worker-prod",
                                "kind": "docker",
                                "run_by": "jenkins",
                                "job": "team/worker",
                                "stages": ["prod"],
                            },
                        ]
                    },
                }
            ),
            self.repo,
        )

    def test_a_dispatched_target_of_another_scope_does_not_block(self):
        self.assertEqual(self.deployer.runnable(name="worker-prod"), [])
        self.assertEqual(
            [t.name for t in self.deployer.observed(name="worker-prod")],
            ["worker-prod"],
        )

    def test_a_target_left_out_by_name_is_never_built(self):
        with self.assertRaises(ConfigError) as caught:
            self.deployer.runnable(stage="prod")

        self.assertIn("'nowhere'", str(caught.exception))
        self.assertEqual(self.deployer.runnable(name="worker-prod", stage="prod"), [])

    def test_the_chosen_target_still_reports_its_own_error(self):
        with self.assertRaises(ConfigError) as caught:
            self.deployer.runnable(stage="dev")

        self.assertIn("no jenkins server is connected", str(caught.exception))


class OneRunForTargetsOnOneJobTest(TempCase):
    def setUp(self):
        super().setUp()
        from action_platform.abc.ci_runner import CIRunner
        from action_platform.core.context import Run, RunRef

        class Jenkins(CIRunner):
            name = "jenkins"
            started: list = []

            def test(self):
                return None

            def start(self, job, ref, params=None):
                self.started.append((job, params))
                return RunRef(id="queue:1")

            def run_of(self, job, ref):
                return Run(number=4, status="success", url="https://ci/job/4/")

            def stages(self, job, number):
                return []

        self.repo = platform_repo(Path(self.tmp_path))
        self.jenkins = Jenkins()
        target = {
            "kind": "pypi",
            "package": "app",
            "run_by": "jenkins",
            "observe": False,
            "job": "team/app-prod",
            "version_parameter": "RELEASE_TAG",
        }
        config = Config.from_dict(
            {
                "scopes": [
                    {"name": "prod-a", "criticality": "high"},
                    {"name": "prod-b", "criticality": "high"},
                ],
                "deploy": {
                    "targets": [
                        {**target, "name": "a", "stages": ["prod-a"]},
                        {**target, "name": "b", "stages": ["prod-b"]},
                    ]
                },
            }
        )
        config.ci = [self.jenkins]
        self.deployer = Deployer(config, self.repo)

    def test_one_build_records_every_target_on_its_own_stage(self):
        results = self.deployer.deploy(version="1.2.3", stage="prod-a")

        self.assertEqual(
            self.jenkins.started, [("team/app-prod", {"RELEASE_TAG": "v1.2.3"})]
        )
        self.assertEqual(
            [(r.target, r.stage, r.ok, r.url) for r in results],
            [
                ("a", None, True, "https://ci/job/4/"),
                ("b", "prod-b", True, "https://ci/job/4/"),
            ],
        )


DENIED = "aws sts failed: An error occurred (AccessDenied) when calling the AssumeRoleWithWebIdentity operation"


class Refused(Recording):
    def __init__(self, at: str) -> None:
        super().__init__()
        self.at = at

    def preflight(self, ctx: Context) -> None:
        if self.at == "preflight":
            raise DeployError(DENIED)

    def deploy(self, ctx: Context) -> DeployResult:
        if self.at == "raise":
            raise DeployError(DENIED)

        return DeployResult(ok=False, target=self.name, version="1.2.3", error=DENIED)


class AwsRefusalTest(TempCase):
    def setUp(self):
        super().setUp()
        self.repo = platform_repo(Path(self.tmp_path))

    def deployer(self, at: str) -> Deployer:
        config = Config.from_dict({"scopes": [{"name": "dev", "criticality": "test"}]})
        config._deploy = [Refused(at)]

        return Deployer(
            config,
            self.repo,
            identity=lambda audience: "h.eyJzdWIiOiJvcmc6YWNtZTpwOmEifQ.s",
        )

    def test_every_way_a_refusal_reaches_the_caller_carries_the_explanation(self):
        with self.assertRaises(DeployError) as pre:
            self.deployer("preflight").deploy(version="1.2.3", stage="dev")

        with self.assertRaises(DeployError) as raised:
            self.deployer("raise").deploy(version="1.2.3", stage="dev")

        returned = self.deployer("return").deploy(version="1.2.3", stage="dev")[0].error

        for text in (str(pre.exception), str(raised.exception), returned):
            self.assertIn("org:acme:… is not trusted by", text)
            self.assertIn("add acme to the connect stack's Organizations", text)
            self.assertNotIn("AccessDenied", text)


class DeployCoversScopesTest(TempCase):
    def setUp(self):
        super().setUp()
        self.repo = platform_repo(Path(self.tmp_path))
        config = Config.from_dict(
            {
                "scopes": [
                    {"name": "prod", "criticality": "high"},
                    {"name": "worker", "criticality": "high"},
                ]
            }
        )
        config._deploy = [Covering()]
        self.deployer = Deployer(config, self.repo)

    def test_one_deploy_records_the_outcome_on_each_covered_scope(self):
        results = self.deployer.deploy(version="1.2.3", stage="prod")

        self.assertEqual(
            [(r.stage, r.version, r.ok) for r in results],
            [(None, "1.2.3", True), ("dev", "1.2.3", True), ("worker", "1.2.3", True)],
        )

    def test_a_target_covering_nothing_adds_no_record(self):
        results = self.deployer.deploy(version="1.2.3", stage="worker")

        self.assertEqual(len(results), 1)


class Receiving(Recording):
    def environment(self, ctx: Context, variables: dict[str, str]) -> None:
        self.seen.append(("environment", ctx.next_version, ",".join(sorted(variables))))


class NoWorkload(Recording):
    no_workload = True


class Leaking(Recording):
    def environment(self, ctx: Context, variables: dict[str, str]) -> None:
        raise RuntimeError(f"refused {variables['AP_RUNTIME_TOKEN']}")


class WorkloadEnvTest(TempCase):
    def setUp(self):
        super().setUp()
        self.repo = platform_repo(Path(self.tmp_path))
        self.config = Config.from_dict({"scopes": [{"name": "prod"}]})

    def deployer(self, target: DeployTarget) -> Deployer:
        self.config._deploy = [target]

        return Deployer(self.config, self.repo)

    def test_the_target_receives_the_workload_env_before_its_deploy(self):
        target = Receiving()
        env = {
            "AP_RUNTIME_TOKEN": "apsr_x",
            "AP_API_URL": "https://platform.example.com",
        }

        results = self.deployer(target).deploy(
            version="1.2.3", stage="prod", workload_env=env
        )

        self.assertTrue(results[0].ok)
        self.assertEqual(
            [s[0] for s in target.seen], ["preflight", "environment", "deploy"]
        )
        self.assertEqual(target.seen[1][2], "AP_API_URL,AP_RUNTIME_TOKEN")

    def test_a_target_without_the_hook_is_refused_before_it_is_touched(self):
        target = Recording()

        with self.assertRaises(DeployError) as caught:
            self.deployer(target).deploy(
                version="1.2.3", stage="prod", workload_env={"AP_API_URL": "x"}
            )

        self.assertIn(
            "fake cannot receive the workload environment", str(caught.exception)
        )
        self.assertIn("no_workload", str(caught.exception))
        self.assertEqual(target.seen, [])

    def test_a_target_without_the_hook_deploys_when_nothing_is_handed(self):
        target = Recording()

        results = self.deployer(target).deploy(version="1.2.3", stage="prod")

        self.assertTrue(results[0].ok)

    def test_a_target_with_no_workload_deploys_without_the_hook(self):
        target = NoWorkload()

        results = self.deployer(target).deploy(
            version="1.2.3", stage="prod", workload_env={"AP_API_URL": "x"}
        )

        self.assertTrue(results[0].ok)
        self.assertEqual([s[0] for s in target.seen], ["preflight", "deploy"])

    def test_a_failing_hook_fails_the_deploy_without_the_values(self):
        target = Leaking()

        with self.assertRaises(DeployError) as caught:
            self.deployer(target).deploy(
                version="1.2.3",
                stage="prod",
                workload_env={"AP_RUNTIME_TOKEN": "apsr_secretvalue"},
            )

        self.assertIn(
            "fake could not set the workload environment", str(caught.exception)
        )
        self.assertNotIn("apsr_secretvalue", str(caught.exception))
        self.assertIsNone(caught.exception.__cause__)
        self.assertNotIn("deploy", [s[0] for s in target.seen])

    def test_a_dry_run_or_no_env_hands_nothing(self):
        target = Receiving()
        deployer = self.deployer(target)

        deployer.deploy(
            version="1.2.3", stage="prod", dry_run=True, workload_env={"A": "b"}
        )
        deployer.deploy(version="1.2.3", stage="prod")

        self.assertNotIn("environment", [s[0] for s in target.seen])
