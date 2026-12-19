"""The workload environment contract: every deploy target either sets the variables a deploy hands it, or declares it has no workload to set them on."""

from __future__ import annotations

from collections.abc import Mapping

from action_platform.abc.deploy_target import DeployTarget
from action_platform.core.context import Context
from action_platform.core.exception import DeployError
from action_platform.core.security.redact import redact


def receives_environment(target: DeployTarget | type[DeployTarget]) -> bool:
    """Whether `target` implements `environment` itself rather than inheriting the base that refuses."""
    kind = target if isinstance(target, type) else type(target)

    return kind.environment is not DeployTarget.environment


def has_no_workload(target: DeployTarget | type[DeployTarget]) -> bool:
    """Whether `target` declared `no_workload = True`: it ships nothing that runs, so it has no environment to set."""
    return getattr(target, "no_workload", False) is True


def conforms(target: DeployTarget | type[DeployTarget]) -> bool:
    """Whether `target` honours the contract: it implements `environment` or declares `no_workload`."""
    return receives_environment(target) or has_no_workload(target)


def missing_hook(name: str) -> str:
    return f"{name} cannot receive the workload environment: the target implements no environment(ctx, variables) hook and does not declare no_workload; update its plugin before deploying an app with platform secrets"


def require_environment(
    targets: list[DeployTarget], variables: Mapping[str, str]
) -> None:
    """Refuse the deploy before any target is touched when one of `targets` could not receive non-empty `variables`."""
    if not variables:
        return

    missing = [t.name for t in targets if not conforms(t)]

    if missing:
        raise DeployError("; ".join(missing_hook(name) for name in missing))


def hand_environment(
    target: DeployTarget, ctx: Context, variables: Mapping[str, str]
) -> None:
    """Give `target` the `variables` for its workload; a failure is a DeployError naming the target, with every value masked."""
    if not variables or has_no_workload(target):
        return

    if not receives_environment(target):
        raise DeployError(missing_hook(target.name))

    try:
        target.environment(ctx, dict(variables))
    except Exception as e:
        reason = redact(str(e), variables.values())

        raise DeployError(
            f"{target.name} could not set the workload environment: {reason}"
        ) from None
