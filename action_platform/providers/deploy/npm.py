"""npm: a release is there when the registry answers for the version."""

from __future__ import annotations

from urllib.parse import quote

from action_platform.core.exception import TargetOptionMissing
from action_platform.providers.deploy.pipeline_published import PipelinePublishedTarget


class DeployNpm(PipelinePublishedTarget):
    """
    Args:
        package (str): the package name, scoped or not.
        registry (str | None): another registry; default registry.npmjs.org.
    """

    name = "npm"

    def __init__(
        self, package: str = "", registry: str | None = None, **_: object
    ) -> None:
        if not package:
            raise TargetOptionMissing(
                "npm", "package", "@scope/name", "the package the pipeline publishes"
            )

        self.package = package
        self.registry = (registry or "https://registry.npmjs.org").rstrip("/")

    def registry_for(self, criticality: str) -> str:
        return "npm-next" if criticality == "test" else "npm"

    def verify(self, version: str, stage: str | None = None) -> bool:
        return self._exists(
            f"{self.registry}/{quote(self.package, safe='@')}/{version}"
        )

    def url(self, version: str, stage: str | None = None) -> str | None:
        return f"https://www.npmjs.com/package/{self.package}/v/{version}"
