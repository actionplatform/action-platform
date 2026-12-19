"""What a target someone else's pipeline publishes to shares: no deploy steps, a destination to ask."""

from __future__ import annotations

import json
import time
import urllib.error
import urllib.request
from collections.abc import Callable

from action_platform.abc.deploy_target import DeployTarget
from action_platform.core.context import Check, Context, DeployResult
from action_platform.core.exception import DeployError, ProviderError
from action_platform.core.security import destination

SETTLE_SECONDS = 300
SETTLE_FIRST_PAUSE = 5
SETTLE_MAX_PAUSE = 60


class PipelinePublishedTarget(DeployTarget):
    name: str
    no_workload = True

    def registry_for(self, criticality: str) -> str:
        """Where a scope of `criticality` publishes: the registry itself, or its test counterpart for a `test` scope, when the kind has one."""
        return self.name

    def preflight(self, ctx: Context) -> None:
        raise DeployError(
            f"{self.name} is published by a pipeline outside the platform; the platform only verifies it"
        )

    def deploy(self, ctx: Context) -> DeployResult:
        raise DeployError(
            f"{self.name} is published by a pipeline outside the platform; the platform only verifies it"
        )

    def readiness(self, ctx: Context) -> list[Check]:
        version = ctx.next_version

        try:
            published = self.verify(version, ctx.stage)
        except ProviderError as e:
            return [
                Check(
                    "destination.reachable",
                    False,
                    str(e),
                    severity="warning",
                    fix="the registry did not answer; check the network or the package name",
                )
            ]

        where = self.url(version, ctx.stage) or self.name
        blocked = published and not ctx.observed

        return [
            Check(
                "destination.version",
                not blocked,
                f"{version} is already at {where}"
                if published
                else f"{version} is not yet at {self.name}",
                fix="publishing the same version twice fails; cut a new release"
                if blocked
                else None,
            )
        ]

    def settled(
        self,
        version: str,
        stage: str | None = None,
        within: float = SETTLE_SECONDS,
        pause: Callable[[float], None] = time.sleep,
    ) -> bool:
        """`verify`, asked again with a growing pause until the destination lists `version` or `within` seconds have passed: a registry lists a release some time after the pipeline published it."""
        deadline = time.monotonic() + within
        wait = SETTLE_FIRST_PAUSE

        while True:
            if self.verify(version, stage):
                return True

            left = deadline - time.monotonic()

            if left <= 0:
                return False

            pause(min(wait, left))
            wait = min(wait * 2, SETTLE_MAX_PAUSE)

    @staticmethod
    def _json(url: str) -> dict | None:
        """The JSON document at `url`, or None when the destination says it has none."""
        req = urllib.request.Request(
            url,
            method="GET",
            headers={"user-agent": "action-platform", "accept": "application/json"},
        )

        try:
            with destination.urlopen(req, timeout=30) as res:
                return json.loads(res.read())
        except urllib.error.HTTPError as e:
            if e.code in (401, 403, 404):
                return None

            raise ProviderError(f"GET {url} → {e.code}") from e
        except urllib.error.URLError as e:
            raise ProviderError(f"cannot reach {url}: {e.reason}") from e
        except ValueError as e:
            raise ProviderError(f"GET {url}: not JSON") from e

    @staticmethod
    def _exists(url: str, headers: dict[str, str] | None = None) -> bool:
        req = urllib.request.Request(
            url,
            method="GET",
            headers={"user-agent": "action-platform", **(headers or {})},
        )

        try:
            with destination.urlopen(req, timeout=30) as res:
                return 200 <= res.status < 300
        except urllib.error.HTTPError as e:
            if e.code in (401, 403, 404):
                return False

            raise ProviderError(f"GET {url} → {e.code}") from e
        except urllib.error.URLError as e:
            raise ProviderError(f"cannot reach {url}: {e.reason}") from e
