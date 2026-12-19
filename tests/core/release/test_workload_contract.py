from pathlib import Path

import pytest

from action_platform.abc import DeployTarget
from action_platform.core.context import Context
from action_platform.core.exception import DeployError
from action_platform.core.module import load_deploy_targets
from action_platform.core.release.workload import (
    conforms,
    hand_environment,
    receives_environment,
    require_environment,
)
from action_platform.providers.deploy import BUILTIN_DEPLOY_TARGETS
from action_platform.providers.deploy.dispatched import (
    DispatchedTarget,
    UnverifiedTarget,
)
from action_platform.providers.deploy.pypi import DeployPypi
from action_platform.testing.operations import MockTarget

KNOWN: dict[str, type] = {
    **BUILTIN_DEPLOY_TARGETS,
    **load_deploy_targets(),
    "dispatched": DispatchedTarget,
    "unverified": UnverifiedTarget,
    "mock": MockTarget,
}


class Bare(DeployTarget):
    name = "bare"

    def preflight(self, ctx: Context) -> None:
        return None

    def deploy(self, ctx: Context):
        raise AssertionError("never deployed")


class Runner:
    name = "github_actions"


@pytest.mark.parametrize("kind", sorted(KNOWN))
def test_every_known_target_receives_the_environment_or_declares_no_workload(
    kind,
):
    target = KNOWN[kind]

    assert conforms(target), (
        f"{kind} ({target.__module__}.{target.__qualname__}) implements no environment(ctx, variables) and does not declare no_workload = True"
    )


def test_a_target_that_implements_nothing_does_not_conform():
    assert not conforms(Bare)
    assert not receives_environment(Bare())


def test_the_base_hook_refuses():
    with pytest.raises(NotImplementedError):
        Bare().environment(Context(repo_root=Path("."), stage="prod"), {"A": "b"})


def test_the_refusal_names_every_target_missing_the_hook():
    with pytest.raises(DeployError) as caught:
        require_environment([Bare(), MockTarget()], {"AP_RUNTIME_TOKEN": "t"})

    assert "bare cannot receive the workload environment" in str(caught.value)
    assert "mock" not in str(caught.value)


def test_nothing_handed_needs_no_hook():
    require_environment([Bare()], {})


def test_a_dispatched_target_hands_the_variables_to_its_inner_target():
    inner = MockTarget()
    target = DispatchedTarget(inner, Runner(), "deploy.yml")

    hand_environment(target, Context(repo_root=Path("."), stage="prod"), {"A": "b"})

    assert inner.environments == [{"A": "b"}]


def test_a_dispatched_registry_has_no_workload():
    target = DispatchedTarget(DeployPypi(package="x"), Runner(), "publish.yml")

    assert target.no_workload is True
    hand_environment(target, Context(repo_root=Path("."), stage="prod"), {"A": "b"})


def test_a_dispatched_target_without_a_provider_fails_loudly():
    target = DispatchedTarget(UnverifiedTarget("custom"), Runner(), "deploy.yml")

    with pytest.raises(DeployError) as caught:
        hand_environment(
            target,
            Context(repo_root=Path("."), stage="prod"),
            {"AP_RUNTIME_TOKEN": "apsr_v"},
        )

    assert "custom is deployed by its job" in str(caught.value)
    assert "apsr_v" not in str(caught.value)
