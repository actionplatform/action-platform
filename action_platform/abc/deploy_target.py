"""DeployTarget ABC — the lifecycle every deploy target answers to.

Vocabulary mirrors what a deployment scope needs over its life: provision the
target once, ship versions, move traffic, undo, inspect, tear down, and — for
every target, whoever executed the deploy — verify that a version is there. A
target that cannot do one of them raises NotImplementedError and the CLI says so.
"""

from abc import ABC, abstractmethod
from pathlib import Path
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from action_platform.abc.observe_driver import ObserveDriver
    from action_platform.abc.target_operations import TargetOperations
    from action_platform.core.context import Check, Context, DeployResult, Diagnosis
    from action_platform.core.language_runtime import RuntimeVersion


class DeployTarget(ABC):
    """DeployTarget"""

    name: str
    no_workload: bool = False

    @classmethod
    def defaults(cls, manifest: dict[str, Any]) -> dict[str, Any]:
        """The fields of its `[deploy]` entry the kind's overlay sets, from the project's platform.toml: options for the provider and, when a pipeline publishes it, `run_by` and `workflow`. None by default."""
        return {}

    @classmethod
    def runtimes(cls, language: str) -> "list[RuntimeVersion] | None":
        """The runtimes the target runs an app in `language` on, the `[project] runtime` values it accepts; None when it runs any, as a container that brings its own does."""
        return None

    @classmethod
    def pin_runtime(cls, root: Path, runtime: str) -> list[str]:
        """Rewrite the target's files in the checkout at `root` so they run `runtime`; the paths it changed, relative to `root`."""
        return []

    @abstractmethod
    def preflight(self, ctx: "Context") -> None:
        """Validate credentials, tooling, artifacts. Raise DeployError otherwise."""

    def create(self, ctx: "Context") -> None:
        """Provision the target itself (stack, app, registry). Idempotent."""
        raise NotImplementedError(f"{self.name} cannot create")

    def environment(self, ctx: "Context", variables: dict[str, str]) -> None:
        """Set `variables` in the deployed workload's environment for this deploy, with the mechanism the target already uses for it; called before `deploy`. Every target implements it, or declares `no_workload = True` when it ships nothing that runs; a deploy that hands variables to a target with neither is refused."""
        raise NotImplementedError(
            f"{self.name} cannot receive the workload environment"
        )

    def lock_key(self, ctx: "Context") -> str | None:
        """What a deploy to `ctx.stage` changes that other apps or scopes may deploy to as well, such as a stack: two deploys with the same key never run at once. None by default."""
        return None

    @abstractmethod
    def deploy(self, ctx: "Context") -> "DeployResult":
        """Ship the current version."""

    def covers(self, ctx: "Context") -> list[str]:
        """The other scopes one deploy to `ctx.stage` also ships to, when they share its stack or app: each gets the same outcome as its own deployment record. None by default."""
        return []

    def switch_traffic(self, ctx: "Context", weight: int) -> None:
        """Move `weight` percent of traffic to the newest version (blue-green)."""
        raise NotImplementedError(f"{self.name} cannot switch traffic")

    def rollback(self, ctx: "Context", to_version: str | None = None) -> None:
        """Revert to `to_version` or the previous one."""
        raise NotImplementedError(f"{self.name} cannot rollback")

    def diagnose(self, ctx: "Context") -> "Diagnosis":
        """Health, last deploy, logs pointer."""
        raise NotImplementedError(f"{self.name} cannot diagnose")

    def delete(self, ctx: "Context") -> None:
        """Tear the target down."""
        raise NotImplementedError(f"{self.name} cannot delete")

    def readiness(self, ctx: "Context") -> "list[Check]":
        """What can be verified about a deploy of `ctx.next_version` to `ctx.stage` without building or changing anything: credentials, permissions, the destination's state. Each finding is a Check; an empty list means the target has nothing to say."""
        return []

    def verify(self, version: str, stage: str | None = None) -> bool:
        """Whether `version` is really at the destination — asked after any executor reported success."""
        raise NotImplementedError(f"{self.name} cannot verify")

    def url(self, version: str, stage: str | None = None) -> str | None:
        """Where `version` can be seen at the destination, when the target knows."""
        return None

    def operations(self) -> "TargetOperations | None":
        """The steps a deployment strategy may ask of this target; None runs `recreate` only, through `deploy`."""
        return None

    def observer(self, ctx: "Context") -> "ObserveDriver | None":
        """What reads this target's logs, traces and alerts in `ctx.stage`, resolved from what its deploy knows; None when nothing does."""
        return None
