"""App › Deploy targets: the `[deploy]` table of the platform's configuration, edited one target at a time."""

from __future__ import annotations

from functools import cached_property
from typing import Any

from action_platform.core.config import target_defaults
from action_platform.core.exception import ConfigError, TemplateError
from action_platform.core.scaffold.catalog import Cloud, Matrix
from action_platform.core.target_edit import (
    drop_target,
    entry_of,
    legacy_to_list,
    overlaps,
    put_target,
)
from action_platform.core.targets import EMBEDDED_EXECUTORS, TargetSpec, parse_targets
from action_platform.plugins import registry
from action_platform.providers.deploy import BUILTIN_DEPLOY_TARGETS
from app.core.db import DbSession
from app.core.db.models import App
from app.core.errors import Invalid, NotFound
from app.modules.governance import FreezesService
from app.repositories.configuration.config_store import ConfigStore
from app.repositories.deployments import AwsLegacyPrefixes
from app.repositories.workspace.registry import Registry
from app.schemas.deploy_targets import DeployTargetRequest
from app.services.configuration.service import ConfigurationService
from app.services.deploy_targets.providers import provided
from app.services.deployments import legacy_names
from app.services.integrations.plugins.connections import env_prefix, owners_of
from app.services.scopes import ScopesService
from app.services.templates import TemplateRepos

RUNNERS = ["platform", *EMBEDDED_EXECUTORS]


class DeployTargetsService:
    def __init__(
        self, registry_: Registry, configs: ConfigStore, db: DbSession
    ) -> None:
        self.registry = registry_
        self.configs = configs
        self.db = db
        self.config = ConfigurationService(registry_, configs)
        self.scopes = ScopesService(db, configs)

    def read(self, app: App, organization_id: str) -> dict:
        deploy = self._deploy(app)
        specs = self._specs(deploy)
        clouds = self._clouds(app)
        pending = bool(self.registry.drafts.paths(app.registry_id))
        names = self.scopes.names(app)
        guarded = self.scopes.guarded(app)
        marked = {
            str(t.get("name") or t.get("kind")): bool(t.get("overlay"))
            for t in deploy.get("targets") or []
            if isinstance(t, dict)
        }
        legacy = AwsLegacyPrefixes(self.db).of_app(app.id)

        return {
            "targets": [
                {
                    **self._row(spec, deploy, clouds, marked, pending),
                    "legacy_names": legacy_names(spec, names, legacy),
                    "guarded": any(spec.serves(s) for s in guarded),
                }
                for spec in specs
            ],
            "kinds": self._kinds(organization_id, clouds, self._excluded(app)),
            "scopes": names,
            "guarded_scopes": guarded,
            "runners": RUNNERS,
            "overlaps": overlaps(specs, names),
            "pending": pending,
            "held": self.configs.held(app.registry_id),
        }

    def guarded_scopes(
        self, app: App, name: str | None = None, stages: list[str] | None = None
    ) -> list[str]:
        """The scopes of criticality medium or above that the target `name` serves as it is, or a target listing `stages` would serve (none listed: every scope)."""
        return self.serving(app, self.scopes.guarded(app), name, stages)

    def serving(
        self,
        app: App,
        among: list[str],
        name: str | None = None,
        stages: list[str] | None = None,
    ) -> list[str]:
        """The scopes of `among` that the target `name` serves as it is, or a target listing `stages` would serve (none listed: every scope)."""
        served: set[str] = set()

        if name is not None:
            spec = next(
                (t for t in self._specs(self._deploy(app)) if t.name == name), None
            )

            if spec is not None:
                served |= {s for s in among if spec.serves(s)}

        if stages is not None:
            served |= {s for s in among if not stages or s in stages}

        return [s for s in among if s in served]

    def unfrozen(
        self,
        app: App,
        organization_id: str,
        change: str,
        name: str | None = None,
        stages: list[str] | None = None,
    ) -> None:
        """Refuse `change` to the target `name`, or to a target listing `stages`, while a freeze holds a scope it serves before or after it (409, code `frozen`)."""
        freezes = FreezesService(self.db)
        holds = freezes.holding(app, organization_id, self.scopes.of(app))

        if holds:
            freezes.keeps_targets(
                holds, self.serving(app, list(holds), name, stages), change
            )

    def served_guarded(self, app: App) -> list[str]:
        """The scopes of criticality medium or above that some target serves."""
        specs = self._specs(self._deploy(app))

        return [s for s in self.scopes.guarded(app) if any(t.serves(s) for t in specs)]

    def guarded_targets(self, app: App) -> list[str]:
        """The targets that serve a scope of criticality medium or above."""
        guarded = self.scopes.guarded(app)

        return [
            spec.name
            for spec in self._specs(self._deploy(app))
            if any(spec.serves(s) for s in guarded)
        ]

    def add(self, app: App, body: DeployTargetRequest) -> None:
        self._put(app, body, None)

    def update(self, app: App, name: str, body: DeployTargetRequest) -> None:
        self._put(app, body, name)

    def remove(self, app: App, name: str) -> None:
        deploy = self._deploy(app)

        try:
            result = drop_target(deploy, name, self._cloud_names(app))
        except ConfigError as e:
            raise NotFound(str(e)) from e

        self._write(app, result)

    def apply_overlay(self, app: App, name: str) -> str:
        """Apply the overlay of the target `name`; the overlay's name."""
        deploy = self._deploy(app)
        spec = next((t for t in self._specs(deploy) if t.name == name), None)

        if spec is None:
            raise NotFound(f"no deploy target named {name!r}")

        self._overlay(app, spec.kind)
        entry = {**self._completed(app, self._raw(deploy, name)), "overlay": True}
        self._write(app, self._merged(app, deploy, entry, name))

        return spec.kind

    def check(self, app: App, body: DeployTargetRequest, replacing: str | None) -> None:
        """Refuse a target `add` or `update` would refuse, without writing it."""
        entry = self._entry(body)
        refused = self._excluded(app).get(entry["kind"])

        if refused is not None:
            raise Invalid(refused[1])

        self._merged(app, self._deploy(app), entry, replacing)

    def _put(self, app: App, body: DeployTargetRequest, replacing: str | None) -> None:
        entry = self._entry(body)
        refused = self._excluded(app).get(entry["kind"])

        if refused is not None:
            raise Invalid(refused[1])

        deploy = self._deploy(app)
        result = self._merged(app, deploy, entry, replacing)

        if body.overlay:
            self._overlay(app, entry["kind"])
            entry = {**self._completed(app, entry), "overlay": True}
            result = self._merged(app, deploy, entry, replacing)

        self._write(app, result)

    def _merged(
        self, app: App, deploy: dict, entry: dict, replacing: str | None
    ) -> dict:
        try:
            return put_target(
                deploy,
                entry,
                replacing,
                self.scopes.names(app),
                self._cloud_names(app),
            )
        except ConfigError as e:
            raise (NotFound if "no deploy target named" in str(e) else Invalid)(
                str(e)
            ) from e

    def _completed(self, app: App, entry: dict) -> dict:
        """`entry` with what its kind's overlay sets for this app (an image, the workflow that publishes it) wherever the entry says nothing."""
        found = target_defaults(
            str(entry["kind"]), self.configs.get(app.registry_id) or {}
        )

        return {**entry, **{k: v for k, v in found.items() if k not in entry}}

    def _write(self, app: App, deploy: dict) -> None:
        data = dict(self.configs.get(app.registry_id) or {})

        if deploy:
            data["deploy"] = deploy
        else:
            data.pop("deploy", None)

        self.configs.set(app.registry_id, data)

    def _deploy(self, app: App) -> dict:
        return dict((self.configs.get(app.registry_id) or {}).get("deploy") or {})

    @staticmethod
    def _specs(deploy: dict) -> list[TargetSpec]:
        try:
            return parse_targets(deploy)
        except ConfigError as e:
            raise Invalid(f"the configuration's deploy targets are invalid: {e}") from e

    @staticmethod
    def _raw(deploy: dict, name: str) -> dict:
        listed = legacy_to_list(deploy)

        return dict(
            next(t for t in listed["targets"] if (t.get("name") or t["kind"]) == name)
        )

    @staticmethod
    def _entry(body: DeployTargetRequest) -> dict[str, Any]:
        options = {
            **body.options,
            "workflow": body.workflow,
            "job": body.job,
            "version_parameter": body.version_parameter,
            "stage_parameter": body.stage_parameter,
        }

        try:
            entry = entry_of(
                body.name or "",
                body.kind,
                body.run_by,
                body.stages,
                body.observe,
                options,
            )
        except ConfigError as e:
            raise Invalid(str(e)) from e

        if body.run_by == "platform":
            for key in ("workflow", "job", "version_parameter", "stage_parameter"):
                entry.pop(key, None)

        return entry

    def _overlay(self, app: App, kind: str) -> None:
        if kind not in self._clouds(app):
            raise Invalid(f"no overlay for {kind} supports this app")

        self.config.apply_overlay(app.registry_id, kind)

    @cached_property
    def _matrix(self) -> Matrix | None:
        try:
            _, matrix = TemplateRepos.resolve(None)
        except TemplateError:
            return None

        return matrix

    def _clouds(self, app: App) -> dict[str, Cloud]:
        matrix = self._matrix

        if matrix is None:
            return {}

        config = self.configs.config_of(app.registry_id)

        return {
            c.name: c
            for c in matrix.clouds
            if c.supports(
                config.project_type or "",
                config.language or "",
                config.project_template,
            )
        }

    def _excluded(self, app: App) -> dict[str, tuple[Cloud, str]]:
        matrix = self._matrix

        if matrix is None:
            return {}

        config = self.configs.config_of(app.registry_id)
        template = config.project_template

        return {
            c.name: (c, reason)
            for c in matrix.clouds
            if (reason := c.excluded(template)) is not None
        }

    def _cloud_names(self, app: App) -> list[str]:
        return list(self._clouds(app))

    def _row(
        self,
        spec: TargetSpec,
        deploy: dict,
        clouds: dict[str, Cloud],
        marked: dict[str, bool],
        pending: bool,
    ) -> dict:
        legacy = bool(deploy.get("target")) and spec.name == deploy["target"]

        return {
            "name": spec.name,
            "kind": spec.kind,
            "run_by": spec.run_by,
            "stages": list(spec.stages),
            "workflow": spec.workflow,
            "job": spec.job,
            "version_parameter": spec.version_parameter,
            "stage_parameter": spec.stage_parameter,
            "observe": spec.observe,
            "options": {
                k: v
                for k, v in spec.options.items()
                if k not in ("workflow", "job", "version_parameter", "stage_parameter")
            },
            "legacy": legacy,
            "overlay": self._state(
                spec.kind in clouds, legacy or marked.get(spec.name, False), pending
            ),
            "overlay_name": spec.kind if spec.kind in clouds else None,
        }

    @staticmethod
    def _state(has_overlay: bool, applied: bool, pending: bool) -> str:
        if not has_overlay:
            return "not_needed"

        if not applied:
            return "missing"

        return "pending" if pending else "applied"

    def _kinds(
        self,
        organization_id: str,
        clouds: dict[str, Cloud],
        excluded: dict[str, tuple[Cloud, str]],
    ) -> list[dict]:
        plugins = {
            env_prefix(row.slug): (row.slug, row.plugin.title)
            for row in registry.installed().enabled()
        }
        kinds = provided()
        by_kind = {
            kind: plugins[env_prefix(kind)]
            for kind in kinds
            if env_prefix(kind) in plugins
        }
        owners = owners_of(
            self.db, [slug for slug, _ in by_kind.values()], organization_id
        )
        rows = []

        for kind in sorted({*BUILTIN_DEPLOY_TARGETS, *kinds}):
            plugin = by_kind.get(kind)
            connected, reason = True, None

            if plugin is not None and owners[plugin[0]] is None:
                connected = False
                reason = f"Connect {plugin[1]} under Settings › Plugins to use it."

            if kind in excluded:
                connected, reason = False, excluded[kind][1]

            rows.append(
                {
                    "kind": kind,
                    "label": plugin[1] if plugin else kind,
                    "source": "plugin" if kind in kinds else "builtin",
                    "plugin": plugin[0] if plugin else None,
                    "connected": connected,
                    "reason": reason,
                    "overlay": kind if kind in clouds else None,
                    "icon": (clouds[kind].icon or None) if kind in clouds else None,
                    "description": clouds[kind].description if kind in clouds else "",
                }
            )

        known = {row["kind"] for row in rows}

        for kind, cloud in sorted(clouds.items()):
            if kind not in known:
                rows.append(self._unprovided(kind, cloud))

        known |= set(clouds)

        for kind, (cloud, reason) in sorted(excluded.items()):
            if kind not in known:
                rows.append(
                    {**self._unprovided(kind, cloud), "reason": reason, "overlay": None}
                )

        return rows

    @staticmethod
    def _unprovided(kind: str, cloud: Cloud) -> dict:
        return {
            "kind": kind,
            "label": kind,
            "source": "overlay",
            "plugin": None,
            "connected": False,
            "reason": f"No plugin deploys {kind} on this platform.",
            "overlay": kind,
            "icon": cloud.icon or None,
            "description": cloud.description,
        }


__all__ = ["DeployTargetsService"]
