"""Optional Sentry reporting, shared by the CLI and the API."""

from __future__ import annotations

try:
    import sentry_sdk
except ImportError:
    sentry_sdk = None

from action_platform import __version__
from action_platform.runtime.options import ObservabilityConfig


def observe(
    component: str, config: ObservabilityConfig, version: str | None = None
) -> bool:
    """Start Sentry for `component` with the `config` its entry point read; an empty dsn or a missing SDK leaves it off."""
    if not config.dsn:
        return False

    if sentry_sdk is None:
        return False

    sentry_sdk.init(
        dsn=config.dsn,
        release=f"{component}@{version or __version__}",
        environment=config.environment,
        send_default_pii=False,
        enable_logs=True,
        traces_sample_rate=config.traces_sample_rate,
    )
    sentry_sdk.set_tag("component", component)

    return True


def report(error: BaseException) -> None:
    """Send `error` to Sentry when reporting is on; a no-op otherwise."""
    if sentry_sdk is None:
        return

    sentry_sdk.capture_exception(error)
