from contextlib import nullcontext
from datetime import datetime, timedelta, timezone

import pytest

from action_platform.abc.ci_runner import CIRunner, LogChunk, Stage
from action_platform.core.config import Config
from action_platform.core.context import Context, Run, RunRef
from action_platform.core.exception import DeployError
from action_platform.core.release.deploy import Deployer
from action_platform.providers.deploy.dispatched import DispatchedTarget
from action_platform.providers.deploy.pypi import DeployPypi


class FakeRunner(CIRunner):
    name = "github_actions"

    def __init__(self, statuses):
        self.statuses = list(statuses)
        self.started = []

    def test(self):
        return None

    def start(self, job, ref, params=None):
        self.started.append((job, ref, params))
        return RunRef(id=f"{job}@{ref}")

    def runs(self, job, limit=50):
        status = self.statuses.pop(0) if len(self.statuses) > 1 else self.statuses[0]
        return [
            Run(
                number=7,
                status=status,
                url="https://github.com/o/r/actions/runs/7",
                branch="v1.2.0",
                trigger="workflow_dispatch",
                started_at=datetime.now(timezone.utc) + timedelta(seconds=1),
            )
        ]


def context(tmp_path, criticality="high"):
    return Context(
        repo_root=tmp_path,
        next_version="1.2.0",
        stage="prod",
        criticality=criticality,
        tag="v1.2.0",
    )


def test_deploy_dispatches_the_workflow_on_the_tag_and_follows_the_run(
    tmp_path, monkeypatch
):
    monkeypatch.setattr("action_platform.providers.deploy.dispatched.POLL_SECONDS", 0)
    inner = DeployPypi(package="my-lib")
    monkeypatch.setattr(inner, "verify", lambda version, stage=None: True)
    runner = FakeRunner(["queued", "running", "success"])
    target = DispatchedTarget(inner, runner, "publish.yml")

    result = target.deploy(context(tmp_path))

    assert runner.started == [
        ("publish.yml", "v1.2.0", {"version": "1.2.0", "registry": "pypi"})
    ]
    assert result.ok
    assert result.url == "https://pypi.org/project/my-lib/1.2.0/"


def test_a_version_listed_late_is_asked_again_until_it_is_there(tmp_path, monkeypatch):
    monkeypatch.setattr("action_platform.providers.deploy.dispatched.POLL_SECONDS", 0)
    pauses = []
    monkeypatch.setattr(
        "action_platform.providers.deploy.dispatched.dispatch.pause", pauses.append
    )
    inner = DeployPypi(package="my-lib")
    answers = [False, False, True]
    monkeypatch.setattr(inner, "verify", lambda version, stage=None: answers.pop(0))
    target = DispatchedTarget(inner, FakeRunner(["success"]), "publish.yml")

    result = target.deploy(context(tmp_path))

    assert result.ok
    assert result.verified is True
    assert result.error is None
    assert answers == []
    assert pauses[-2:] == [5, 10]


def test_a_version_still_missing_is_unverified_not_failed(tmp_path, monkeypatch):
    monkeypatch.setattr("action_platform.providers.deploy.dispatched.POLL_SECONDS", 0)
    inner = DeployPypi(package="my-lib")
    monkeypatch.setattr(inner, "verify", lambda version, stage=None: False)
    target = DispatchedTarget(inner, FakeRunner(["success"]), "publish.yml")
    ctx = context(tmp_path)
    ctx.env["AP_VERIFY_TIMEOUT"] = "0"

    result = target.deploy(ctx)

    assert result.ok
    assert result.verified is False
    assert "1.2.0 was not at pypi after 0s; sync asks again" in result.error


def test_a_failed_run_fails_the_deploy(tmp_path, monkeypatch):
    monkeypatch.setattr("action_platform.providers.deploy.dispatched.POLL_SECONDS", 0)
    target = DispatchedTarget(
        DeployPypi(package="my-lib"), FakeRunner(["failure"]), "publish.yml"
    )

    result = target.deploy(context(tmp_path))

    assert not result.ok
    assert "failure" in result.error
    assert result.url == "https://github.com/o/r/actions/runs/7"


def test_config_wraps_ci_run_targets_and_keeps_stages(tmp_path):
    config = Config.from_dict(
        {
            "project": {"name": "lib"},
            "source_host": {"kind": "github", "repo": "o/r"},
            "deploy": {
                "targets": [
                    {
                        "name": "pypi",
                        "kind": "pypi",
                        "run_by": "github_actions",
                        "workflow": "publish.yml",
                        "package": "lib",
                    },
                    {
                        "name": "testpypi",
                        "kind": "pypi",
                        "run_by": "github_actions",
                        "workflow": "publish.yml",
                        "package": "lib",
                        "index_url": "https://test.pypi.org",
                        "stages": ["testpypi"],
                    },
                ]
            },
        }
    )

    dispatched = config.dispatched()

    assert [t.name for t in dispatched] == ["pypi", "testpypi"]
    assert all(isinstance(t, DispatchedTarget) for t in dispatched)
    assert dispatched[0].runner.name == "github_actions"
    assert config.deploy == []
    assert [t.name for t in config.targets if t.serves("pypi")] == ["pypi"]


def test_a_test_scope_publishes_to_the_test_registry(tmp_path, monkeypatch):
    monkeypatch.setattr("action_platform.providers.deploy.dispatched.POLL_SECONDS", 0)
    inner = DeployPypi(package="my-lib")
    asked = []
    monkeypatch.setattr(
        inner, "_exists", lambda url, headers=None: asked.append(url) or True
    )
    runner = FakeRunner(["success"])
    target = DispatchedTarget(inner, runner, "publish.yml")

    result = target.deploy(context(tmp_path, criticality="test"))

    assert runner.started[0][2] == {"version": "1.2.0", "registry": "testpypi"}
    assert asked == ["https://test.pypi.org/pypi/my-lib/1.2.0/json"]
    assert result.url == "https://test.pypi.org/project/my-lib/1.2.0/"


def test_the_target_may_fix_its_registry(tmp_path):
    config = Config.from_dict(
        {
            "project": {"name": "lib"},
            "source_host": {"kind": "github", "repo": "o/r"},
            "deploy": {
                "targets": [
                    {
                        "name": "pypi",
                        "kind": "pypi",
                        "run_by": "github_actions",
                        "workflow": "publish.yml",
                        "package": "lib",
                        "registry": "internal",
                    },
                ]
            },
        }
    )

    assert config.dispatched()[0].registry(context(tmp_path, "test")) == "internal"


class FakeJenkins(CIRunner):
    name = "jenkins"

    def __init__(self, statuses, waits=1):
        self.statuses = list(statuses)
        self.waits = waits
        self.started = []

    def test(self):
        return None

    def start(self, job, ref, params=None):
        self.started.append((job, ref, params))
        return RunRef(id="queue:9")

    def run_of(self, job, ref):
        if self.waits:
            self.waits -= 1
            return None

        status = self.statuses.pop(0) if len(self.statuses) > 1 else self.statuses[0]

        return Run(
            number=31,
            status=status,
            url="https://ci.acme.io/job/team/job/app-prod/31/",
            params={"RELEASE_TAG": "v1.2.0"},
        )

    def stages(self, job, number):
        return [("Migrate", "SUCCESS"), ("Publish", "IN_PROGRESS")]


def jenkins_config(ci=None):
    config = Config.from_dict(
        {
            "project": {"name": "app"},
            "deploy": {
                "targets": [
                    {
                        "name": "lambda-prod",
                        "kind": "pypi",
                        "package": "app",
                        "run_by": "jenkins",
                        "observe": False,
                        "job": "team/app-prod",
                        "version_parameter": "RELEASE_TAG",
                        "stages": ["prod-lambda"],
                    },
                    {
                        "name": "container-prod",
                        "kind": "pypi",
                        "package": "app",
                        "run_by": "jenkins",
                        "observe": False,
                        "job": "team/app-prod",
                        "version_parameter": "RELEASE_TAG",
                        "stages": ["prod-container"],
                    },
                    {
                        "name": "watched",
                        "kind": "pypi",
                        "package": "app",
                        "run_by": "jenkins",
                        "job": "team/app-prod",
                    },
                ]
            },
        }
    )
    config.ci = list(ci or [])

    return config


def test_a_jenkins_job_starts_with_the_release_parameter_alone(tmp_path, monkeypatch):
    monkeypatch.setattr("action_platform.providers.deploy.dispatched.POLL_SECONDS", 0)
    runner = FakeJenkins(["running", "success"])
    target = jenkins_config([runner]).dispatched()[0]
    target.inner.verify = lambda version, stage=None: False

    result = target.deploy(context(tmp_path))

    assert runner.started == [("team/app-prod", "", {"RELEASE_TAG": "v1.2.0"})]
    assert result.ok is True
    assert result.verified is True
    assert result.url == "https://ci.acme.io/job/team/job/app-prod/31/"


def test_a_failed_jenkins_build_fails_the_deploy(tmp_path, monkeypatch):
    monkeypatch.setattr("action_platform.providers.deploy.dispatched.POLL_SECONDS", 0)
    target = jenkins_config([FakeJenkins(["failure"])]).dispatched()[0]

    result = target.deploy(context(tmp_path))

    assert result.ok is False
    assert result.verified is False
    assert result.error == "jenkins run ended failure"


class FailingJenkins(FakeJenkins):
    def log_tail(self, job, number, node=None, limit=None):
        lines = "\n".join(f"step {n}" for n in range(40))

        return LogChunk(
            text=f"{lines}\nTOKEN=ghp_abcdefghijklmnopqrstuvwxyz0123456789\n",
            next_start=0,
        )


def test_a_failed_jenkins_build_ends_with_its_link_and_log_tail(tmp_path, monkeypatch):
    monkeypatch.setattr("action_platform.providers.deploy.dispatched.POLL_SECONDS", 0)
    target = jenkins_config([FailingJenkins(["failure"])]).dispatched()[0]

    result = target.deploy(context(tmp_path))

    assert result.ok is False
    assert result.url == "https://ci.acme.io/job/team/job/app-prod/31/"
    assert result.error.startswith("jenkins run ended failure\nstep 21\n")
    assert "step 20" not in result.error
    assert "ghp_abcdefghijklmnopqrstuvwxyz0123456789" not in result.error


def test_jenkins_targets_need_a_connected_server():
    import pytest

    from action_platform.core.exception import ConfigError

    with pytest.raises(ConfigError, match="no jenkins server is connected"):
        jenkins_config().dispatched()


def test_jenkins_targets_observe_unless_told_otherwise():
    config = jenkins_config([FakeJenkins(["success"])])

    assert [t.name for t in config.dispatched()] == ["lambda-prod", "container-prod"]
    assert [t.name for t in config.targets if t.observed] == ["watched"]


def test_targets_on_one_job_share_its_run():
    config = jenkins_config()

    assert [t.name for t in config.runs_with("lambda-prod")] == ["container-prod"]
    assert config.runs_with("watched") == []


def test_a_jenkins_target_without_a_version_parameter_is_refused(tmp_path):
    import pytest

    from action_platform.core.exception import DeployError

    target = DispatchedTarget(
        DeployPypi(package="x"), FakeJenkins(["success"]), "team/app"
    )

    with pytest.raises(DeployError, match="version_parameter"):
        target.preflight(context(tmp_path))


def test_stages_are_logged_once_each(tmp_path, monkeypatch):
    monkeypatch.setattr("action_platform.providers.deploy.dispatched.POLL_SECONDS", 0)
    lines = []
    monkeypatch.setattr(
        "action_platform.providers.deploy.dispatched.logger.info",
        lambda msg, *args: lines.append(msg % args),
    )
    target = jenkins_config([FakeJenkins(["running", "running", "success"], waits=0)])
    target = target.dispatched()[0]

    target.deploy(context(tmp_path))

    assert lines.count("run 31: stage Migrate SUCCESS") == 1
    assert lines.count("run 31: stage Publish IN_PROGRESS") == 1


def test_a_build_cancelled_in_the_queue_fails_only_this_target(tmp_path, monkeypatch):
    from action_platform.core.exception import DeployError

    monkeypatch.setattr("action_platform.providers.deploy.dispatched.POLL_SECONDS", 0)
    runner = FakeJenkins(["success"], waits=0)

    def cancelled(job, ref):
        raise DeployError("the build of team/app-prod was cancelled in the queue")

    runner.run_of = cancelled
    target = jenkins_config([runner]).dispatched()[0]

    result = target.deploy(context(tmp_path))

    assert result.ok is False
    assert "cancelled in the queue" in result.error


def test_a_jenkins_job_dispatches_a_kind_with_no_provider(tmp_path, monkeypatch):
    monkeypatch.setattr("action_platform.providers.deploy.dispatched.POLL_SECONDS", 0)
    runner = FakeJenkins(["running", "success"])
    config = Config.from_dict(
        {
            "project": {"name": "app"},
            "deploy": {
                "targets": [
                    {
                        "name": "amplify-dev",
                        "kind": "aws/amplify",
                        "run_by": "jenkins",
                        "observe": False,
                        "job": "team/app-dev",
                        "version_parameter": "RELEASE_TAG",
                        "stages": ["dev"],
                    }
                ]
            },
        }
    )
    config.ci = [runner]
    target = config.dispatched()[0]

    result = target.deploy(context(tmp_path))

    assert runner.started == [("team/app-dev", "", {"RELEASE_TAG": "v1.2.0"})]
    assert result.ok is True
    assert target.diagnose(context(tmp_path)).status == "unknown"


def test_a_workflow_dispatches_a_kind_with_no_provider_on_the_tag(
    tmp_path, monkeypatch
):
    monkeypatch.setattr("action_platform.providers.deploy.dispatched.POLL_SECONDS", 0)
    runner = FakeRunner(["running", "success"])
    config = Config.from_dict(
        {
            "project": {"name": "app"},
            "source_host": {"kind": "github", "repo": "acme/app"},
            "deploy": {
                "targets": [
                    {
                        "name": "hostinger",
                        "kind": "hostinger",
                        "run_by": "github_actions",
                        "workflow": "deploy.yml",
                    }
                ]
            },
        }
    )
    target = config.dispatched()[0]
    target.runner = runner

    result = target.deploy(context(tmp_path))

    assert runner.started == [
        ("deploy.yml", "v1.2.0", {"version": "1.2.0", "registry": "hostinger"})
    ]
    assert result.ok is True
    assert result.url == "https://github.com/o/r/actions/runs/7"


def test_a_failed_workflow_fails_a_kind_with_no_provider(tmp_path, monkeypatch):
    monkeypatch.setattr("action_platform.providers.deploy.dispatched.POLL_SECONDS", 0)
    runner = FakeRunner(["failure"])
    config = Config.from_dict(
        {
            "project": {"name": "app"},
            "source_host": {"kind": "github", "repo": "acme/app"},
            "deploy": {
                "targets": [
                    {
                        "name": "hostinger",
                        "kind": "hostinger",
                        "run_by": "github_actions",
                        "workflow": "deploy.yml",
                    }
                ]
            },
        }
    )
    target = config.dispatched()[0]
    target.runner = runner

    result = target.deploy(context(tmp_path))

    assert result.ok is False
    assert "failure" in result.error


class MemoryJournal:
    def __init__(self, runs=None, stopping=False):
        self.runs = dict(runs or {})
        self.stopping = stopping

    def known(self, target):
        return self.runs.get(target)

    def started(self, target, run):
        self.runs[target] = run

    def wait(self, seconds):
        return self.stopping


def test_the_journal_holds_the_run_with_its_number_once_known(tmp_path, monkeypatch):
    from action_platform.runtime import dispatch

    monkeypatch.setattr("action_platform.providers.deploy.dispatched.POLL_SECONDS", 0)
    journal = MemoryJournal()
    target = jenkins_config([FakeJenkins(["running", "failure"])]).dispatched()[0]

    with dispatch.journal(journal):
        result = target.deploy(context(tmp_path))

    run = journal.runs["lambda-prod"]
    assert (run["ref"], run["number"], run["tag"]) == ("queue:9", 31, "v1.2.0")
    assert run["url"] == "https://ci.acme.io/job/team/job/app-prod/31/"
    assert result.ok is False


def test_a_run_the_journal_holds_is_followed_without_starting_another(
    tmp_path, monkeypatch
):
    from action_platform.runtime import dispatch

    monkeypatch.setattr("action_platform.providers.deploy.dispatched.POLL_SECONDS", 0)

    class Known(FakeJenkins):
        def run_of(self, job, ref):
            raise NotImplementedError

        def run(self, job, number):
            return Run(number=number, status="failure", url="https://ci/31/")

    runner = Known(["running"], waits=0)
    journal = MemoryJournal(
        {
            "lambda-prod": {
                "ref": "queue:9",
                "tag": "v1.2.0",
                "since": datetime.now(timezone.utc).isoformat(),
                "number": 31,
                "url": "https://ci/31/",
            }
        }
    )
    target = jenkins_config([runner]).dispatched()[0]

    with dispatch.journal(journal):
        result = target.deploy(context(tmp_path))

    assert runner.started == []
    assert (result.ok, result.url) == (False, "https://ci/31/")


def test_a_shutdown_suspends_the_follow_and_leaves_the_run_in_the_journal(tmp_path):
    import pytest

    from action_platform.runtime import dispatch

    journal = MemoryJournal(stopping=True)
    target = jenkins_config([FakeJenkins(["running"], waits=0)]).dispatched()[0]

    with dispatch.journal(journal), pytest.raises(dispatch.Suspended):
        target.deploy(context(tmp_path))

    assert journal.runs["lambda-prod"]["number"] == 31


class StagedRunner(FakeRunner):
    def __init__(self, statuses, stages):
        super().__init__(statuses)
        self.jobs = stages

    def stages(self, job, number):
        return [
            Stage(id=str(i), name=n, status=s) for i, (n, s) in enumerate(self.jobs)
        ]


def gated(runner):
    return DispatchedTarget(
        DeployPypi(package="my-lib"), runner, "publish.yml", gates=("integration",)
    )


def test_skipped_gates_reach_the_workflow_as_an_input(tmp_path, monkeypatch):
    monkeypatch.setattr("action_platform.providers.deploy.dispatched.POLL_SECONDS", 0)
    runner = FakeRunner(["failure"])
    ctx = context(tmp_path)
    ctx.skip_gates = ("integration",)

    gated(runner).deploy(ctx)

    assert runner.started[0][2] == {
        "version": "1.2.0",
        "registry": "pypi",
        "skip_gates": "integration",
    }


def test_a_failed_gate_is_reported_apart_from_the_package(tmp_path, monkeypatch):
    monkeypatch.setattr("action_platform.providers.deploy.dispatched.POLL_SECONDS", 0)
    runner = StagedRunner(
        ["failure"],
        [
            ("Run Tests / test", "success"),
            ("integration / Issue a real document", "failure"),
            ("Deploy to PyPI", "aborted"),
        ],
    )

    result = gated(runner).deploy(context(tmp_path))

    assert not result.ok
    assert result.failure == "gate"
    assert "gate integration / Issue a real document failed" in result.error
    assert "not the package" in result.error


def test_a_failed_package_job_is_a_package_failure(tmp_path, monkeypatch):
    monkeypatch.setattr("action_platform.providers.deploy.dispatched.POLL_SECONDS", 0)
    runner = StagedRunner(
        ["failure"],
        [("integration", "success"), ("Deploy to PyPI", "failure")],
    )

    result = gated(runner).deploy(context(tmp_path))

    assert result.failure == "package"
    assert "Deploy to PyPI failed" in result.error


def test_config_hands_a_target_its_gates():
    config = Config.from_dict(
        {
            "project": {"name": "lib"},
            "source_host": {"kind": "github", "repo": "o/r"},
            "deploy": {
                "targets": [
                    {
                        "name": "pypi",
                        "kind": "pypi",
                        "run_by": "github_actions",
                        "workflow": "publish.yml",
                        "package": "lib",
                        "gates": ["integration"],
                    }
                ]
            },
        }
    )

    assert config.dispatched()[0].gates == ("integration",)


def test_a_deploy_refuses_to_skip_a_gate_the_target_does_not_declare(
    tmp_path, monkeypatch
):
    config = Config.from_dict(
        {
            "project": {"name": "lib"},
            "scopes": [{"name": "prod", "criticality": "high"}],
        }
    )
    deployer = Deployer(config, tmp_path)
    target = gated(FakeRunner(["success"]))
    monkeypatch.setattr(deployer, "_context", lambda **_: context(tmp_path))
    monkeypatch.setattr(deployer, "release_tag", lambda version: ("v1.2.0", "1.2.0"))
    monkeypatch.setattr(deployer, "targets", lambda name, stage: [target])
    monkeypatch.setattr(deployer, "at_release", lambda tag: nullcontext())

    with pytest.raises(DeployError, match="pypi has no gate smoke"):
        deployer.deploy(dry_run=True, skip_gates=("smoke",))

    assert deployer.deploy(dry_run=True, skip_gates=("integration",))[0].ok


class MissingJob(FakeRunner):
    name = "jenkins"

    def runs(self, job, limit=50):
        from action_platform.core.exception import ProviderError

        raise ProviderError(f"jenkins: job {job} answered 404")


def test_readiness_reads_the_job_a_sync_reads(tmp_path):
    target = DispatchedTarget(
        DeployPypi(package="x"), FakeRunner(["success"]), "publish.yml"
    )

    found = [c for c in target.readiness(context(tmp_path)) if c.id == "ci.reachable"]

    assert [(c.ok, c.detail) for c in found] == [
        (True, "github_actions answers for publish.yml")
    ]


def test_readiness_fails_for_a_job_the_server_does_not_know(tmp_path):
    target = DispatchedTarget(
        DeployPypi(package="x"), MissingJob(["success"]), "team/app-prod"
    )

    found = [c for c in target.readiness(context(tmp_path)) if c.id == "ci.reachable"]

    assert [(c.ok, c.detail) for c in found] == [
        (False, "jenkins: job team/app-prod answered 404")
    ]


def component_config():
    target = {"run_by": "github_actions", "kind": "pypi", "package": "lib"}

    return Config.from_dict(
        {
            "project": {"name": "platform"},
            "source_host": {"kind": "github", "repo": "o/r"},
            "components": {"api": {"path": "api"}, "web": {"path": "web"}},
            "deploy": {
                "targets": [
                    {**target, "name": "pypi", "workflow": "publish.yml"},
                    {
                        **target,
                        "name": "api-images",
                        "workflow": "images.yml",
                        "component": "api",
                        "stages": ["web-production"],
                    },
                    {
                        **target,
                        "name": "web-images",
                        "workflow": "images.yml",
                        "component": "web",
                        "stages": ["web-production"],
                    },
                ]
            },
        }
    )


@pytest.mark.parametrize(
    ("component", "shipped"),
    [("web", ["web-images"]), ("api", ["api-images"]), ("", ["pypi"])],
)
def test_a_release_ships_only_to_the_targets_of_its_component(
    tmp_path, component, shipped
):
    deployer = Deployer(component_config(), tmp_path)

    found = deployer.shipping(None, None, component)

    assert [t.name for t in found] == shipped


def test_a_component_no_target_ships_is_refused(tmp_path):
    deployer = Deployer(component_config(), tmp_path)

    with pytest.raises(DeployError, match="no deploy target ships web releases"):
        deployer.shipping("pypi", None, "web")
