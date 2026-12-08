"""Installed plugins: found through the `action_platform.plugins` entry-point group, switched on and off by `plugins.json`, handed the MCP server and the CLI to register on, and told when something happened."""

from __future__ import annotations

import functools
import importlib
from collections.abc import Callable
from dataclasses import dataclass
from importlib.metadata import entry_points
from pathlib import Path
from typing import TYPE_CHECKING, Any

from action_platform.abc.plugin import ConnectionCheck, Plugin, Surface
from action_platform.core.exception import ActionPlatformError
from action_platform.core.wiring import wired
from action_platform.plugins.options import FileOptions, Options
from action_platform.plugins.scope import ScopedOptions
from action_platform.plugins.state import PluginState
from action_platform.runtime.logging import attach, logger

if TYPE_CHECKING:
    from action_platform.core.context import Context, DeployResult, PRRef
    from action_platform.core.service_access.provider import AccessProvider

GROUP = "action_platform.plugins"
PERMISSION_RANK = {"read": 1, "write": 2, "admin": 3}
FAILURES: dict[str, str] = {}
RESERVED = {
    "access": "the core owns access: uninstall it and install the plugin of each service (apx-jenkins, apx-sentry, apx-dokploy)",
    "ci": "the core's pipelines_* tools and `action-platform pipelines` read every CI server through the runner its plugin registers",
    "github": "GitHub access is part of the platform, on the organization's GitHub connection: uninstall apx-github",
}


class PluginError(ActionPlatformError):
    """A plugin that cannot be loaded, or a slug nobody installed."""


@dataclass
class Loaded:
    plugin: Plugin
    package: str = ""
    version: str = ""

    @property
    def slug(self) -> str:
        return self.plugin.slug

    @property
    def module(self) -> str:
        return type(self.plugin).__module__.split(".")[0]


class PluginTools:
    """The `mcp` a plugin registers on: every tool comes out as `<slug>_<name>` (hyphens in the slug become underscores — MCP clients accept `[A-Za-z0-9_-]` only) through the server's own decorator (schemas, readable errors) and refuses to run while the plugin is disabled."""

    def __init__(
        self, mcp: Any, slug: str, plugins: Plugins, decorator: Callable
    ) -> None:
        self.mcp = mcp
        self.slug = slug
        self.plugins = plugins
        self.decorator = decorator
        self.prefix = slug.replace("-", "_")

    def tool(self, **options: Any) -> Callable:
        def decorate(fn: Callable) -> Callable:
            @functools.wraps(fn)
            def guarded(*args: Any, **kwargs: Any) -> Any:
                if not self.plugins.is_enabled(self.slug):
                    raise PluginError(
                        f"plugin {self.slug} is disabled: action-platform plugin enable {self.slug}"
                    )

                return fn(*args, **kwargs)

            options.setdefault("name", f"{self.prefix}_{fn.__name__}")

            return self.decorator(self.mcp, **options)(guarded)

        return decorate

    def prompt(self, **options: Any) -> Callable:
        return self.mcp.prompt(**options)


class Slots:
    """The wiring as one plugin sees it: `replace` records who did it, so disabling the plugin undoes exactly its replacements."""

    def __init__(self, slug: str) -> None:
        self.slug = slug

    def replace(self, slot: str, impl: type) -> None:
        wired.replace(slot, impl, by=self.slug)

    def resolve(self, slot: str) -> type:
        return wired.resolve(slot)

    def slots(self) -> list[str]:
        return wired.slots()

    def __getattr__(self, slot: str) -> Any:
        if slot.startswith("_"):
            raise AttributeError(slot)

        return wired.resolve(slot)


class Plugins:
    def __init__(self, found: list[Loaded], state: PluginState | None = None) -> None:
        self.found = found
        self.state = state or PluginState.load()
        self.seen_stamp = self.state.stamp()
        self.options_factory: Callable[[str], Options] = _options_factory

    @classmethod
    def discover(cls, state: PluginState | None = None) -> Plugins:
        plugins = cls(cls.find(), state)
        present = {row.slug for row in plugins.found}

        for slug in [
            slug
            for slug, row in plugins.state.plugins.items()
            if row.removed and slug not in present
        ]:
            plugins.state.forget(slug)

        plugins.seen_stamp = plugins.state.stamp()

        return plugins

    @staticmethod
    def find(known: set[str] | None = None) -> list[Loaded]:
        """Every plugin the entry points name; `known` skips slugs already loaded, so a refresh brings only what was installed since."""
        found: list[Loaded] = []
        importlib.invalidate_caches()

        for ep in entry_points(group=GROUP):
            if known is not None and ep.name in known:
                continue

            try:
                loaded = ep.load()
                plugin = loaded() if isinstance(loaded, type) else loaded
            except Exception as e:
                FAILURES[ep.name] = f"{type(e).__name__}: {e}"
                logger.warning(f"plugin {ep.name} failed to load: {e}")

                continue

            if not isinstance(plugin, Plugin):
                FAILURES[ep.name] = "not an action_platform.abc.Plugin"
                logger.warning(
                    f"plugin {ep.name} is not an action_platform.abc.Plugin; skipped"
                )

                continue

            if plugin.slug in RESERVED:
                FAILURES[ep.name] = (
                    f"slug {plugin.slug!r} is reserved: {RESERVED[plugin.slug]}"
                )
                logger.warning(FAILURES[ep.name])

                continue

            FAILURES.pop(ep.name, None)

            dist = getattr(ep, "dist", None)
            entry = Loaded(
                plugin,
                getattr(dist, "name", "") or "",
                getattr(dist, "version", "") or "",
            )
            attach(entry.module)
            found.append(entry)

        return found

    def refresh(self) -> list[Loaded]:
        """Reread `plugins.json` and pick up packages installed since discovery — the Jenkins move: a new plugin joins the running process, registered on the same surfaces. Already-loaded code stays as it is; an upgrade or a removal takes a restart."""
        self.state = PluginState.load(self.state.file)
        self.seen_stamp = self.state.stamp()
        new = self.find(known={row.slug for row in self.found})
        self.found.extend(new)

        for row in new:
            if self.is_enabled(row.slug):
                self._register(row)

        return new

    def stale(self) -> bool:
        return self.state.stamp() != self.seen_stamp

    def get(self, slug: str) -> Loaded:
        for row in self.found:
            if row.slug == slug:
                return row

        installed = ", ".join(sorted(r.slug for r in self.found)) or "none"

        raise PluginError(f"no plugin {slug!r} installed (installed: {installed})")

    def is_enabled(self, slug: str) -> bool:
        return self.state.enabled(slug)

    def enable(self, slug: str) -> None:
        """Switch on and register again, so the slots the plugin replaces come back."""
        row = self.get(slug)
        kept = self.state.plugins.get(slug)

        if kept is not None and kept.removed:
            raise PluginError(f"plugin {slug} was removed; restart to finish")

        self.state.set_enabled(slug, True)
        self.seen_stamp = self.state.stamp()
        self._register(row)

    def disable(self, slug: str) -> None:
        """Switch off: tools refuse, hooks skip, and every slot the plugin replaced goes back to the core's class."""
        self.get(slug)
        self.state.set_enabled(slug, False)
        self.seen_stamp = self.state.stamp()

        for name, by in wired.origins().items():
            if by == slug:
                wired.restore(name)

    def enabled(self) -> list[Loaded]:
        return [row for row in self.found if self.is_enabled(row.slug)]

    def listeners(self) -> list[Loaded]:
        """The enabled plugins that take the organization's events."""
        return [row for row in self.enabled() if listens(row.plugin)]

    def disabled_packages(self) -> set[str]:
        """Distributions whose deploy targets, CI runners and overlays must stay out while their plugin is off."""
        return {
            row.package
            for row in self.found
            if row.package and not self.is_enabled(row.slug)
        }

    def rows(self) -> list[dict]:
        return [
            {
                "slug": row.slug,
                "name": row.plugin.title,
                "package": row.package,
                "version": row.version,
                "enabled": self.is_enabled(row.slug),
                "description": row.plugin.description,
                "min_core": row.plugin.min_core,
                "needs": list(row.plugin.needs),
                "options": [o.as_dict() for o in row.plugin.options],
                "overlays": row.plugin.overlays is not None,
                "access": type(row.plugin).access is not Plugin.access,
                "connections": [c.as_dict() for c in row.plugin.connections],
                "replaces": sorted(
                    slot for slot, by in wired.origins().items() if by == row.slug
                ),
            }
            for row in sorted(self.found, key=lambda r: r.slug)
        ]

    def register(
        self, mcp: Any = None, cli: Any = None, decorator: Callable | None = None
    ) -> None:
        """Hand every enabled plugin the surfaces this process has: the MCP server with its tool decorator, the Typer app, and the core's wiring."""
        self._mcp, self._cli, self._decorator = mcp, cli, decorator

        for row in self.enabled():
            self._register(row)

    def _register(self, row: Loaded) -> None:
        mcp = getattr(self, "_mcp", None)
        decorator = getattr(self, "_decorator", None)
        surface = Surface(
            core=Slots(row.slug),
            options=ScopedOptions(row.slug, self.options_for),
            mcp=PluginTools(mcp, row.slug, self, decorator)
            if mcp is not None and decorator is not None
            else None,
            cli=getattr(self, "_cli", None),
        )

        try:
            row.plugin.register(surface)
        except Exception as e:
            logger.warning(f"plugin {row.slug} failed to register: {e}")

    def declares(self, slug: str, kind: str) -> bool:
        """Whether the enabled plugin `slug` reads the organization's connection of `kind`."""
        return any(
            c.kind == kind
            for row in self.enabled()
            if row.slug == slug
            for c in row.plugin.connections
        )

    def connection_scopes(self, kind: str) -> list[str]:
        """The scopes the enabled plugins ask a connection of `kind` for, in the order they first appear."""
        found: list[str] = []

        for row in self.enabled():
            for c in row.plugin.connections:
                if c.kind == kind:
                    found += [s for s in c.scopes if s not in found]

        return found

    def connection_permissions(self, kind: str) -> dict[str, str]:
        """The app permissions the enabled plugins ask a connection of `kind` for, the strongest when two ask for the same one."""
        found: dict[str, str] = {}

        for row in self.enabled():
            for c in row.plugin.connections:
                if c.kind != kind:
                    continue

                for name, level in c.permissions:
                    if PERMISSION_RANK.get(level, 0) > PERMISSION_RANK.get(
                        found.get(name, ""), 0
                    ):
                        found[name] = level

        return found

    def options_for(self, slug: str) -> Options:
        """The plugin's option store — the file backend unless the host process installed another (the API's table)."""
        return self.options_factory(slug)

    def access_providers(
        self, options_for: Callable[[str], Options] | None = None
    ) -> tuple[dict[str, AccessProvider], dict[str, str]]:
        """Access on every service an enabled plugin owns and its options configure, by service name; and why the ones that tried could not be built, by service or plugin slug."""
        options_for = options_for or self.options_for
        providers: dict[str, AccessProvider] = {}
        errors: dict[str, str] = {}

        for row in self.enabled():
            try:
                provider = row.plugin.access(options_for(row.slug))
            except ActionPlatformError as e:
                errors[row.slug] = str(e)

                continue
            except Exception as e:
                logger.warning(f"plugin {row.slug}.access failed: {e}")
                errors[row.slug] = f"{type(e).__name__}: plugin {row.slug} failed"

                continue

            if provider is not None:
                providers[provider.name] = provider

        return providers, errors

    def check_connection(
        self,
        slug: str,
        options: Options,
        identity: Callable[[str], str] | None = None,
    ) -> ConnectionCheck | None:
        """What the enabled plugin `slug` says of `options`; a plugin that raises answers `error`, never an exception."""
        row = self.get(slug)

        if not self.is_enabled(slug):
            raise PluginError(f"plugin {slug} is disabled")

        try:
            return row.plugin.check_connection(options, identity)
        except Exception as e:
            logger.warning(f"plugin {slug}.check_connection failed: {e}")

            return ConnectionCheck("error", f"{type(e).__name__}: {e}")

    def overlay_roots(self) -> list[tuple[str, Path]]:
        """(slug, directory) for every enabled plugin that ships overlays; the directory holds an `index.json` and `cloud/<name>/`."""
        rows: list[tuple[str, Path]] = []

        for row in self.enabled():
            root = row.plugin.overlays

            if root is None:
                continue

            if not (Path(root) / "index.json").exists():
                logger.warning(f"plugin {row.slug}: overlays without index.json")

                continue

            rows.append((row.slug, Path(root)))

        return rows

    def after_release(self, ctx: Context) -> None:
        self._each("after_release", ctx)

    def after_deploy(self, results: list[DeployResult]) -> None:
        self._each("after_deploy", results)

    def after_pull_request(self, ref: PRRef) -> None:
        self._each("after_pull_request", ref)

    def _each(self, hook: str, payload: Any) -> None:
        for row in self.enabled():
            try:
                getattr(row.plugin, hook)(payload)
            except Exception as e:
                logger.warning(f"plugin {row.slug}.{hook} failed: {e}")


def listens(plugin: Plugin) -> bool:
    return type(plugin).routes is not Plugin.routes


_current: Plugins | None = None
_options_factory: Callable[[str], Options] = FileOptions


def use_options(factory: Callable[[str], Options]) -> None:
    """The host process names where plugin options live — the API hands over its table; it holds across rediscoveries."""
    global _options_factory

    _options_factory = factory

    if _current is not None:
        _current.options_factory = factory


def installed() -> Plugins:
    """The plugins of this process — discovered once, refreshed whenever `plugins.json` changed under it (another process installed or switched something)."""
    global _current

    if _current is None:
        _current = Plugins.discover()
    elif _current.stale():
        _current.refresh()

    return _current


def reset() -> None:
    global _current

    _current = None
