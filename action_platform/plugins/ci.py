"""The CI servers plugins bring, read through the CIRunner contract: which runner a machine is connected to, and the plain answers the `pipelines_*` tools and `action-platform pipelines` commands give — the same ones a plugin's own tools hand back.

A server runner is built from three settings, read from the process environment on a machine (`AP_<KIND>_URL`, `AP_<KIND>_USER`, `AP_<KIND>_TOKEN`) and then the options of the plugin that registers it (`url`, `user`, `token`) — on the hosted platform from the organization's options alone.
"""

from __future__ import annotations

import dataclasses
from collections.abc import Callable
from datetime import datetime
from typing import Any

from action_platform.abc.ci_runner import CIRunner
from action_platform.core.exception import ConfigError, ProviderError
from action_platform.core.security.redact import redact, strip_console_notes
from action_platform.plugins.environment import machine_env, stored_options
from action_platform.plugins.options import Options
from action_platform.providers.ci.factory import CI_RUNNERS, build_ci_runner, ci_kinds

KEYS = ("url", "user", "token")
LOG_DEFAULT = 64 * 1024


def server_kinds() -> tuple[str, ...]:
    """The CI servers the installed plugins register, built-in runners left out."""
    return tuple(k for k in ci_kinds() if k not in CI_RUNNERS.classes)


def setting(kind: str, key: str, options: Options | None = None) -> str | None:
    found = machine_env().get(f"AP_{kind}_{key}".upper().replace("-", "_"))

    if not found:
        found = stored_options(kind, options).get(key)

    return str(found) if found else None


def runner(kind: str = "", options: Options | None = None) -> CIRunner:
    """The runner of CI server `kind` — the only one installed when empty — connected with its settings."""
    kinds = server_kinds()

    if not kind:
        if len(kinds) != 1:
            raise ConfigError(
                "name the CI server with kind"
                + (f" ({', '.join(kinds)})" if kinds else "; none is installed")
            )

        kind = kinds[0]

    values = {k: setting(kind, k, options) for k in KEYS}

    if not values["url"]:
        raise ConfigError(
            f"{kind}: set AP_{kind.upper().replace('-', '_')}_URL or the plugin's url option"
        )

    return build_ci_runner(
        kind,
        base_url=values["url"],
        username=values["user"],
        token=values["token"],
    )


def automatic(options: Options | None = None) -> CIRunner:
    """The runner of the CI server this machine is set up for: the only one installed, or the only one with settings; an error names what the environment lacks otherwise."""
    kinds = server_kinds()

    if not kinds:
        raise ConfigError("no CI server plugin is installed on this machine")

    if len(kinds) == 1:
        return runner(kinds[0], options)

    configured = [k for k in kinds if setting(k, "url", options)]

    if len(configured) == 1:
        return runner(configured[0], options)

    if configured:
        raise ConfigError(
            f"several CI servers are set up here ({', '.join(configured)}): unset the variables of the ones this machine does not use"
        )

    missing = ", ".join(f"AP_{k.upper().replace('-', '_')}_URL" for k in kinds)

    raise ConfigError(f"no CI server is set up here: set {missing}")


def plain(value: Any) -> Any:
    """A contract answer as JSON-ready values: dataclasses as dicts, times in ISO 8601."""
    if dataclasses.is_dataclass(value) and not isinstance(value, type):
        out = {f.name: plain(getattr(value, f.name)) for f in dataclasses.fields(value)}

        for name, attr in vars(type(value)).items():
            if isinstance(attr, property):
                out[name] = plain(getattr(value, name))

        return out

    if isinstance(value, datetime):
        return value.isoformat()

    if isinstance(value, dict):
        return {k: plain(v) for k, v in value.items()}

    if isinstance(value, list | tuple):
        return [plain(v) for v in value]

    return value


def _ask(call: Callable[..., Any], *args: Any) -> Any:
    try:
        return call(*args)
    except NotImplementedError as e:
        raise ProviderError(str(e)) from e


def _masked(run: dict[str, Any]) -> dict[str, Any]:
    run["params"] = {k: redact(str(v)) for k, v in run["params"].items()}
    run["parameters"] = run["params"]

    return run


def runs(ci: CIRunner, job: str, limit: int = 20) -> list[dict[str, Any]]:
    """The latest runs of `job`, parameters masked."""
    return [_masked(r) for r in plain(_ask(ci.runs, job, limit))]


def run(ci: CIRunner, job: str, number: int = 0) -> dict[str, Any]:
    """Run `number` of `job`, the latest when 0, its parameters masked."""
    if number <= 0:
        latest = _ask(ci.runs, job, 1)

        if not latest:
            raise ProviderError(f"{job} has no runs")

        number = latest[0].number

    return _masked(plain(_ask(ci.run, job, number)))


def log(
    ci: CIRunner,
    job: str,
    number: int,
    start: int = 0,
    node: str | None = None,
    limit: int | None = None,
    tail: bool = False,
) -> dict[str, Any]:
    """One window of a run's log, or its end with `tail`, console annotations stripped and secrets masked."""
    limit = limit or LOG_DEFAULT

    if tail:
        found = plain(_ask(ci.log_tail, job, number, node or None, limit))
    else:
        found = plain(_ask(ci.log, job, number, start, node or None, limit))

    found["text"] = redact(strip_console_notes(found["text"]))
    found.pop("start", None)
    found.pop("size", None)

    return found


def queue(ci: CIRunner) -> list[dict[str, Any]]:
    return plain(_ask(ci.queue))


__all__ = ["log", "plain", "queue", "run", "runner", "runs", "server_kinds", "setting"]
