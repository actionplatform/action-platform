from pathlib import Path
from unittest import mock

from action_platform.abc import DeployTarget
from action_platform.core.config import Config
from action_platform.core.context import Check, Context, DeployResult
from action_platform.core.exception import DeployError, ProviderError
from action_platform.core.language_runtime import RuntimeVersion
from action_platform.core.release.deploy import Deployer
from action_platform.core.release.readiness import Readiness
from action_platform.core.remote_view import HostView
from action_platform.core.repo_view import LocalView
from action_platform.providers.deploy import DeployPypi
from action_platform.testing.fixtures import TempCase, git, platform_repo
from tests.core.test_repo_view import Host


class Speaking(DeployTarget):
    name = "fake"

    def __init__(self, checks=None, error: str | None = None) -> None:
        self.checks = checks or []
        self.error = error
        self.stages: list[tuple[str, str]] = []

    def preflight(self, ctx: Context) -> None:
        pass

    def deploy(self, ctx: Context) -> DeployResult:
        return DeployResult(ok=True, target=self.name, version=ctx.next_version)

    def readiness(self, ctx: Context) -> list[Check]:
        self.stages.append((ctx.stage, ctx.next_version))

        if self.error:
            raise DeployError(self.error)

        return list(self.checks)


class Pinned(Speaking):
    @classmethod
    def runtimes(cls, language: str) -> list[RuntimeVersion] | None:
        return [RuntimeVersion("python3.12", "python", "Python 3.12")]


class ReadinessTest(TempCase):
    def setUp(self):
        super().setUp()
        self.repo = platform_repo(Path(self.tmp_path))

    def readiness(self, target: DeployTarget) -> Readiness:
        config = Config.from_dict(
            {
                "scopes": [
                    {"name": "dev", "criticality": "test"},
                    {"name": "prod", "criticality": "high"},
                ]
            }
        )
        config._deploy = [target]
        deployer = Deployer(config, self.repo)

        return Readiness(config, self.repo, deployer)

    def by_id(self, checks: list[Check]) -> dict[str, Check]:
        return {c.id: c for c in checks}

    def test_static_checks_pass_on_a_clean_release(self):
        target = Speaking([Check("aws.credentials", True, "account 1")])

        checks = self.by_id(self.readiness(target).check("prod", version="1.2.3"))

        self.assertTrue(checks["deploy.stage"].ok)
        self.assertTrue(checks["release.tag"].ok)
        self.assertTrue(checks["deploy.targets"].ok)
        self.assertEqual(checks["aws.credentials"].target, "fake")
        self.assertEqual(target.stages, [("prod", "1.2.3")])
        self.assertEqual(
            git(self.repo, "rev-parse", "--abbrev-ref", "HEAD"), "feature/1"
        )

    def test_a_manifest_off_the_tag_blocks(self):
        (self.repo / "pyproject.toml").write_text(
            '[project]\nversion = "1.2.2"\n', encoding="utf-8"
        )
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-q", "-m", "chore: manifest")
        git(self.repo, "tag", "v1.3.0")

        checks = self.by_id(self.readiness(Speaking()).check("dev", version="1.3.0"))

        self.assertFalse(checks["manifest.pyproject.toml"].ok)
        self.assertIn("1.2.2", checks["manifest.pyproject.toml"].detail)
        self.assertTrue(checks["manifest.pyproject.toml"].blocking)

    def test_a_missing_lockfile_warns_without_blocking(self):
        (self.repo / "package.json").write_text(
            '{\n  "version": "1.3.0"\n}\n', encoding="utf-8"
        )
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-q", "-m", "chore: manifest")
        git(self.repo, "tag", "v1.3.0")

        checks = self.by_id(self.readiness(Speaking()).check("dev", version="1.3.0"))

        self.assertFalse(checks["lockfile.package.json"].ok)
        self.assertFalse(checks["lockfile.package.json"].blocking)
        self.assertTrue(checks["manifest.package.json"].ok)

    def test_the_runtime_is_checked_against_the_target_and_the_repository(self):
        (self.repo / ".python-version").write_text("3.13\n", encoding="utf-8")
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-q", "-m", "chore: python")
        git(self.repo, "tag", "v1.3.0")
        readiness = self.readiness(Pinned())
        readiness.config.language = "python"
        readiness.config.runtime = "python3.12"

        checks = self.by_id(readiness.check("dev", version="1.3.0"))

        self.assertTrue(checks["runtime.supported"].ok)
        self.assertTrue(checks["runtime.declared"].blocking)
        self.assertEqual(checks["runtime.declared"].target, "fake")
        self.assertEqual(checks["runtime.declared"].level, "static")

    def test_no_runtime_setting_adds_no_check(self):
        checks = self.by_id(self.readiness(Pinned()).check("prod", version="1.2.3"))

        self.assertFalse([k for k in checks if k.startswith("runtime.")])

    def test_an_unknown_release_stops_at_the_tag(self):
        checks = self.readiness(Speaking()).check("prod", version="9.9.9")

        self.assertEqual([c.id for c in checks], ["deploy.stage", "release.tag"])
        self.assertFalse(checks[1].ok)
        self.assertIn("v1.2.3", checks[1].detail)

    def test_a_target_that_raises_becomes_a_failed_check(self):
        checks = self.by_id(
            self.readiness(Speaking(error="no credentials")).check(
                "prod", version="1.2.3"
            )
        )

        self.assertFalse(checks["target.readiness"].ok)
        self.assertEqual(checks["target.readiness"].detail, "no credentials")
        self.assertEqual(checks["target.readiness"].target, "fake")

    def test_an_aws_refusal_to_assume_the_role_says_what_to_change(self):
        denied = "aws sts failed: An error occurred (AccessDenied) when calling the AssumeRoleWithWebIdentity operation"
        raised = self.by_id(
            self.readiness(Speaking(error=denied)).check("prod", version="1.2.3")
        )
        returned = self.by_id(
            self.readiness(Speaking([Check("aws.credentials", False, denied)])).check(
                "prod", version="1.2.3"
            )
        )

        for checks, key in (
            (raised, "target.readiness"),
            (returned, "aws.credentials"),
        ):
            self.assertIn("connect stack's Organizations", checks[key].detail)
            self.assertNotIn("AccessDenied", checks[key].detail)

    def test_an_unknown_stage_is_refused(self):
        checks = self.by_id(self.readiness(Speaking()).check("qa", version="1.2.3"))

        self.assertFalse(checks["deploy.stage"].ok)

    def test_a_candidate_is_refused_by_a_high_scope_and_taken_by_a_test_scope(self):
        git(self.repo, "tag", "v1.3.0-rc.1")
        config = Config.from_dict(
            {
                "scopes": [
                    {"name": "dev", "criticality": "test"},
                    {"name": "prod", "criticality": "high"},
                ]
            }
        )
        config._deploy = [Speaking()]
        readiness = Readiness(config, self.repo, Deployer(config, self.repo))

        prod = self.by_id(readiness.check("prod", version="1.3.0-rc.1"))
        dev = self.by_id(readiness.check("dev", version="1.3.0-rc.1"))
        hotfix = self.by_id(
            readiness.check("prod", version="1.3.0-rc.1", shape="hotfix")
        )

        self.assertFalse(prod["scope.release-shape"].ok)
        self.assertTrue(dev["scope.release-shape"].ok)
        self.assertTrue(hotfix["scope.release-shape"].ok)
        self.assertEqual(prod["deploy.stage"].detail, "prod · web · high")


class ObservedReadinessTest(TempCase):
    def setUp(self):
        super().setUp()
        self.repo = platform_repo(Path(self.tmp_path))

    def check(self, targets: list[dict]) -> dict[str, Check]:
        config = Config.from_dict(
            {
                "scopes": [{"name": "prod", "criticality": "high"}],
                "deploy": {"targets": targets},
            }
        )
        readiness = Readiness(config, self.repo, Deployer(config, self.repo))

        return {c.id: c for c in readiness.check("prod", version="1.2.3")}

    def test_jenkins_targets_are_listed_and_a_published_version_does_not_block(self):
        with mock.patch.object(DeployPypi, "_exists", return_value=True):
            checks = self.check(
                [
                    {
                        "name": "index",
                        "kind": "pypi",
                        "run_by": "jenkins",
                        "job": "team/app-prod",
                        "package": "x",
                    }
                ]
            )

        self.assertTrue(checks["deploy.targets"].ok)
        self.assertEqual(checks["deploy.targets"].detail, "index (observed, jenkins)")
        self.assertTrue(checks["destination.version"].ok)
        self.assertEqual(checks["destination.version"].target, "index")
        self.assertFalse(any(c.blocking for c in checks.values()))

    def test_a_target_without_stages_warns_without_blocking(self):
        checks = self.check([{"name": "a", "kind": "pypi", "run_by": "manual"}])

        self.assertFalse(checks["deploy.stages"].ok)
        self.assertEqual(checks["deploy.stages"].severity, "warning")
        self.assertEqual(checks["deploy.stages"].target, "a")
        self.assertFalse(checks["deploy.stages"].blocking)

    def test_a_target_with_stages_adds_no_warning(self):
        checks = self.check(
            [{"name": "a", "kind": "pypi", "run_by": "manual", "stages": ["dev"]}]
        )

        self.assertNotIn("deploy.stages", checks)

    def test_an_observed_target_never_blocks(self):
        with mock.patch.object(
            DeployPypi, "_exists", side_effect=ProviderError("down")
        ):
            checks = self.check([{"kind": "pypi", "run_by": "manual", "package": "x"}])

        self.assertFalse(checks["destination.reachable"].ok)
        self.assertFalse(any(c.blocking for c in checks.values()))

    def test_a_kind_without_a_provider_adds_no_target_checks(self):
        checks = self.check(
            [{"name": "svc", "kind": "acme/cluster", "run_by": "jenkins", "job": "j"}]
        )

        self.assertTrue(checks["deploy.targets"].ok)
        self.assertEqual(
            {c.level for c in checks.values() if c.id != "scope.release-shape"},
            {"static"},
        )

    def test_a_dispatched_target_without_its_ci_server_names_the_app_context(self):
        checks = self.check(
            [
                {
                    "name": "amplify-prod",
                    "kind": "pypi",
                    "run_by": "jenkins",
                    "observe": False,
                    "job": "team/app-prod",
                    "package": "x",
                }
            ]
        )

        check = checks["deploy.targets"]
        self.assertFalse(check.ok)
        self.assertIn("no jenkins server is connected to the app", check.detail)
        self.assertIn("without a platform app in context", check.fix or "")
        self.assertIn("--app", check.fix or "")

    def test_a_declared_kind_nothing_deploys_says_so_and_how_to_install(self):
        config = Config.from_dict(
            {
                "scopes": [{"name": "prod", "criticality": "high"}],
                "deploy": {"target": "aws/amplify"},
            }
        )
        readiness = Readiness(config, self.repo, Deployer(config, self.repo))

        check = {c.id: c for c in readiness.check("prod", version="1.2.3")}[
            "deploy.targets"
        ]

        self.assertFalse(check.ok)
        self.assertIn(
            "no provider installed for deploy target 'aws/amplify'", check.detail
        )
        self.assertEqual(
            check.fix,
            "no plugin deploys aws/amplify on this platform; "
            "self-hosted: action-platform plugin install aws-amplify",
        )

    def test_a_docker_target_without_an_image_names_the_option_and_how_to_set_it(
        self,
    ):
        config = Config.from_dict(
            {
                "scopes": [{"name": "test", "criticality": "test"}],
                "deploy": {"target": "docker"},
            }
        )
        readiness = Readiness(config, self.repo, Deployer(config, self.repo))

        check = {c.id: c for c in readiness.check("test", version="1.2.3")}[
            "deploy.targets"
        ]

        self.assertFalse(check.ok)
        self.assertIn("the docker target has no image", check.detail)
        self.assertEqual(
            check.fix,
            'add image = "ghcr.io/<owner>/<repo>" to the docker target under [deploy] in platform.toml',
        )

    def test_no_target_at_all_still_blocks(self):
        checks = self.check([])

        self.assertFalse(checks["deploy.targets"].ok)
        self.assertIn("no deploy target configured", checks["deploy.targets"].detail)
        self.assertEqual(
            checks["deploy.targets"].fix,
            "declare a target under [deploy] in platform.toml",
        )


class Reading(Speaking):
    """Reads template.yaml through `ctx.files`, or through `ctx.repo_root` like a plugin from before it."""

    def __init__(self, through_root: bool = False) -> None:
        super().__init__()
        self.through_root = through_root

    def readiness(self, ctx: Context) -> list[Check]:
        if self.through_root:
            present = (ctx.repo_root / "template.yaml").exists()
        else:
            present = ctx.files.exists("template.yaml")

        return [Check("template.present", present, "")]


class ReadinessThroughFilesTest(TempCase):
    FILES = {
        "platform.toml": "[project]\n",
        "pyproject.toml": '[project]\nname = "x"\nversion = "1.2.3"\n',
        "poetry.lock": "",
        "template.yaml": "stack\n",
    }

    def run_with(self, target: DeployTarget) -> tuple[dict[str, Check], list]:
        host = Host(self.FILES)
        config = Config.from_dict({"scopes": [{"name": "dev", "criticality": "test"}]})
        config._deploy = [target]

        with HostView(host, "acme/x", "v1.2.3", at="abc") as files:
            deployer = Deployer(config, self.tmp_path, files=files)
            checks = Readiness(config, self.tmp_path, deployer).check("dev", "1.2.3")

        return {c.id: c for c in checks}, host.calls

    def test_static_checks_and_the_target_read_the_tag_through_the_host(self):
        checks, calls = self.run_with(Reading())

        self.assertTrue(checks["release.tag"].ok)
        self.assertEqual(
            checks["manifest.pyproject.toml"].detail, "pyproject.toml declares 1.2.3"
        )
        self.assertEqual(checks["lockfile.pyproject.toml"].detail, "poetry.lock")
        self.assertTrue(checks["template.present"].ok)
        self.assertNotIn("archive", [c[0] for c in calls])

    def test_a_target_that_reads_repo_root_gets_the_tag_on_disk(self):
        checks, calls = self.run_with(Reading(through_root=True))

        self.assertTrue(checks["template.present"].ok)
        self.assertEqual([c for c in calls if c[0] == "archive"], [("archive", "abc")])

    def test_another_version_than_the_files_read_is_refused(self):
        config = Config.from_dict({"scopes": [{"name": "dev", "criticality": "test"}]})
        files = LocalView(self.tmp_path, ref="v1.2.3")
        deployer = Deployer(config, self.tmp_path, files=files)

        with self.assertRaises(DeployError):
            deployer.release_tag("2.0.0")

        self.assertEqual(deployer.release_tag("1.2.3"), ("v1.2.3", "1.2.3"))


class WorkflowTriggerTest(TempCase):
    BASE = {
        "platform.toml": "[project]\n",
        "pyproject.toml": '[project]\nname = "x"\nversion = "1.2.3"\n',
        "poetry.lock": "",
    }

    def check(self, workflow: str | None, run_by: str = "github_actions"):
        files = dict(self.BASE)

        if workflow is not None:
            files[".github/workflows/publish.yml"] = workflow

        config = Config.from_dict(
            {
                "scopes": [{"name": "dev", "criticality": "test"}],
                "source_host": {"kind": "github", "repo": "acme/x"},
                "deploy": {
                    "targets": [
                        {
                            "name": "index",
                            "kind": "pypi",
                            "run_by": run_by,
                            "workflow": "publish.yml",
                            "package": "x",
                            "stages": ["dev"],
                        }
                    ]
                },
            }
        )

        with (
            mock.patch.object(DeployPypi, "_exists", return_value=False),
            HostView(Host(files), "acme/x", "v1.2.3", at="abc") as view,
        ):
            deployer = Deployer(config, self.tmp_path, files=view)

            return {
                c.id: c
                for c in Readiness(config, self.tmp_path, deployer).check(
                    "dev", "1.2.3"
                )
            }

    def test_a_workflow_started_by_a_release_warns_without_blocking(self):
        checks = self.check("on:\n  release:\n    types: [published]\n")

        self.assertFalse(checks["deploy.workflow"].ok)
        self.assertEqual(checks["deploy.workflow"].severity, "warning")
        self.assertEqual(checks["deploy.workflow"].target, "index")
        self.assertIn("release", checks["deploy.workflow"].detail)
        self.assertIn("workflow_dispatch", checks["deploy.workflow"].fix)
        self.assertFalse(checks["deploy.workflow"].blocking)

    def test_a_workflow_started_by_a_tag_push_warns(self):
        checks = self.check("on:\n  push:\n    tags:\n      - 'v*'\n")

        self.assertIn("push tags", checks["deploy.workflow"].detail)

    def test_a_dispatch_only_workflow_adds_no_warning(self):
        checks = self.check("on:\n  workflow_dispatch:\n    inputs:\n      version:\n")

        self.assertNotIn("deploy.workflow", checks)

    def test_a_push_to_branches_adds_no_warning(self):
        checks = self.check(
            "on:\n  push:\n    branches: [main]\n  workflow_dispatch:\n"
        )

        self.assertNotIn("deploy.workflow", checks)

    def test_a_missing_workflow_file_adds_no_warning(self):
        self.assertNotIn("deploy.workflow", self.check(None))

    def test_a_target_the_platform_does_not_dispatch_adds_no_warning(self):
        checks = self.check(
            "on:\n  release:\n    types: [published]\n", run_by="manual"
        )

        self.assertNotIn("deploy.workflow", checks)
