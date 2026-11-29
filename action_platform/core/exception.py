"""Action Platform exceptions."""

import re


class ActionPlatformError(Exception):
    """Base exception."""


class ConfigError(ActionPlatformError):
    """Invalid or missing configuration."""


class ProviderMissing(ConfigError):
    """A deploy target names a kind no installed provider deploys."""

    def __init__(self, kind: str, installed: list[str]) -> None:
        self.kind = kind
        self.installed = installed
        super().__init__(
            f"no provider installed for deploy target {kind!r} "
            f"(installed: {', '.join(installed) or 'none'})"
        )

    @property
    def plugin(self) -> str:
        """The slug a plugin offering this kind is named by."""
        return re.sub(r"[^A-Za-z0-9]+", "-", self.kind).strip("-").lower()

    @property
    def fix(self) -> str:
        return (
            f"no plugin deploys {self.kind} on this platform; "
            f"self-hosted: action-platform plugin install {self.plugin}"
        )


class TargetOptionMissing(ConfigError):
    """A deploy target lacks an option its provider cannot work without."""

    def __init__(self, kind: str, option: str, example: str, what: str) -> None:
        self.kind = kind
        self.option = option
        self.example = example
        super().__init__(f"the {kind} target has no {option}: {what}")

    @property
    def fix(self) -> str:
        return f'add {self.option} = "{self.example}" to the {self.kind} target under [deploy] in platform.toml'


class ProviderError(ActionPlatformError):
    """Provider operation failed."""


class ReleaseError(ActionPlatformError):
    """Release pipeline failed."""


class DeployError(ActionPlatformError):
    """Deploy pipeline failed."""


class TemplateError(ActionPlatformError):
    """Template lookup or generation failed."""


class BranchProtected(ProviderError):
    """The host refused a commit on a branch its rules protect."""
