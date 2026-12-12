"""The providers the package ships, registered with the core's wiring by the composition root."""

from __future__ import annotations

from action_platform.core import wiring
from action_platform.providers.ci.factory import build_ci_runner
from action_platform.providers.deploy import BUILTIN_DEPLOY_TARGETS
from action_platform.providers.deploy.dispatched import (
    DispatchedTarget,
    UnverifiedTarget,
)
from action_platform.providers.secrets import BUILTIN_SECRET_BACKENDS
from action_platform.providers.source import build_source_host


def register() -> None:
    wiring.register("source_host", build_source_host)
    wiring.register("ci_runner", build_ci_runner)
    wiring.register("deploy_targets", lambda: BUILTIN_DEPLOY_TARGETS)
    wiring.register("dispatched_target", DispatchedTarget)
    wiring.register("unverified_target", UnverifiedTarget)
    wiring.register("secret_backends", lambda: BUILTIN_SECRET_BACKENDS)
