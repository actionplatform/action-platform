"""The install job: per app, the installer's plan on a dry run, else a commit on `chore/<code>` and a pull request on its repository — each app on its own, so one failure never stops the others. An app that already has platform.toml is left alone unless the settings chosen for it differ from its [project] table: then the plan, and the pull request, update those keys."""

from __future__ import annotations

import logging
import os
import subprocess
import tempfile
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any

import tomllib

from action_platform.core.config import Config
from action_platform.core.exception import ActionPlatformError
from action_platform.core.files import CONFIG_FILE, LAST_VERSION_FILE
from action_platform.core.flow.local.repository import Repository
from action_platform.core.flow.workflow import branch_name
from action_platform.core.manifest import Manifest
from action_platform.core.scaffold.installer import (
    LANGUAGE_OPTIONAL,
    NONE,
    Plan,
    resolve_language,
)
from action_platform.core.wiring import wired
from app.core.db.database import Database
from app.core.errors import NotFound
from app.repositories.projects.adoption import AdoptionStore
from app.repositories.workspace.registry import Registry, check_workspace
from app.schemas import SourceCredentials
from app.services.projects.organization_import.directory import ImportDirectory
from app.services.workspace import git_auth as auth

log = logging.getLogger("action_platform.adoption")

MESSAGE = "chore(platform): install the platform"
UPDATE_MESSAGE = "chore(platform): update the platform settings"
SETTINGS = ("type", "language", "ci")
PERMISSION = ("permission", "denied", "403", "forbidden", "not granted")


class NotAdoptable(ActionPlatformError):
    pass


@dataclass(frozen=True)
class InstallOptions:
    type: str = "web"
    ci: str | None = None
    language: str | None = None
    code: str = "platform"
    dry_run: bool = True
    chosen: frozenset[str] = field(default_factory=frozenset)

    @property
    def branch(self) -> str:
        return branch_name("chore", self.code)


@dataclass
class Target:
    id: str
    name: str
    registry_id: str
    credentials: SourceCredentials | None = None
    pull_request: dict[str, Any] | None = None
    problem: str | None = None


def reason_of(error: BaseException) -> str:
    """One line a person can act on: archived and permission refusals named as such."""
    text = (
        error.stderr if isinstance(error, subprocess.CalledProcessError) else ""
    ) or str(error)
    line = next(
        (part.strip() for part in text.splitlines() if part.strip()),
        type(error).__name__,
    )[:300]
    lowered = text.lower()

    if "archived" in lowered:
        return "archived: the repository is read-only"

    if any(marker in lowered for marker in PERMISSION):
        return f"no permission: {line}"

    return line


def without_hooks(repo: Repository) -> None:
    """Stop the hooks the installer writes from running on the job's own commit and push."""
    repo.run(["config", "core.hooksPath", os.devnull])


def settings_of(text: str) -> dict[str, str]:
    """The type, language and ci the [project] table of a platform.toml declares; an absent or unreadable one as empty."""
    try:
        project = tomllib.loads(text).get("project") or {}
    except tomllib.TOMLDecodeError:
        project = {}

    return {
        key: value if isinstance(value := project.get(key), str) else ""
        for key in SETTINGS
    }


def changes_of(
    current: dict[str, str], options: InstallOptions
) -> list[dict[str, str]]:
    """Each setting chosen for the app whose value differs from the manifest's; language `none` is the empty language the manifest writes."""
    out = []

    for key in SETTINGS:
        if key not in options.chosen:
            continue

        wanted = getattr(options, key) or ""

        if key == "language" and wanted == NONE:
            wanted = ""

        if wanted != current[key]:
            out.append({"field": key, "from": current[key], "to": wanted})

    return out


def plan_view(plan: Plan, base: str, branch: str) -> dict[str, Any]:
    seeded = next((s for s in plan.seeds if s.file == LAST_VERSION_FILE), None)
    kept = plan.root / LAST_VERSION_FILE

    if seeded is not None:
        version, source = seeded.version, seeded.source
    elif kept.is_file():
        version, source = kept.read_text(encoding="utf-8").strip(), LAST_VERSION_FILE
    else:
        version, source = "", ""

    return {
        "type": plan.type,
        "language": plan.language,
        "ci": plan.ci,
        "detected_ci": list(plan.detected_ci),
        "created": list(plan.created),
        "kept": list(plan.skipped),
        "warnings": list(plan.warnings),
        "version": version,
        "version_source": source,
        "base": base,
        "branch": branch,
    }


class BulkInstall:
    def __init__(self, database: Database, sealer: Any, registry: Registry) -> None:
        self.database = database
        self.sealer = sealer
        self.registry = registry

    def run(
        self,
        organization_id: str,
        project_id: str,
        app_ids: list[str],
        options: InstallOptions,
        overrides: dict[str, dict[str, str]] | None = None,
    ) -> dict[str, Any]:
        overrides = overrides or {}
        results = [
            self._one(target, self._options_of(options, overrides.get(target.id, {})))
            for target in self._targets(organization_id, project_id, app_ids, options)
        ]

        return {
            "dry_run": options.dry_run,
            "branch": options.branch,
            "apps": results,
            "opened": sum(
                1 for r in results if r["state"] == "pr_open" and not r["skipped"]
            ),
            "skipped": sum(1 for r in results if r["skipped"]),
            "failed": sum(1 for r in results if r["state"] == "failed"),
        }

    @staticmethod
    def _options_of(
        options: InstallOptions, override: dict[str, str]
    ) -> InstallOptions:
        fields = {k: v for k, v in override.items() if k in SETTINGS}

        return replace(
            options,
            type=fields.get("type", options.type),
            language=fields.get("language", options.language),
            ci=fields.get("ci", options.ci),
            chosen=options.chosen | set(fields),
        )

    def _targets(
        self,
        organization_id: str,
        project_id: str,
        app_ids: list[str],
        options: InstallOptions,
    ) -> list[Target]:
        with self.database.session() as db:
            directory = ImportDirectory(db, self.sealer)
            project = directory.project(organization_id, project_id)

            if project is None:
                raise NotFound("project not found")

            wanted = set(app_ids)
            apps = [
                a for a in directory.apps_of(project.id) if not wanted or a.id in wanted
            ]
            name, email = directory.git_author_of(organization_id)
            adoption = AdoptionStore(db)
            known = adoption.of([a.id for a in apps])
            targets = []

            for app in apps:
                target = Target(app.id, app.name, app.registry_id)
                target.pull_request = adoption.open_pull_request(
                    app.id, known.get(app.id), options.branch
                )

                try:
                    creds = directory.writer_for_app(organization_id, app)
                except ActionPlatformError as e:
                    target.problem = f"{e}; reconnect the host"
                    creds = None

                target.credentials = SourceCredentials(
                    **(creds.as_dict() if creds else {}),
                    author_name=name,
                    author_email=email,
                )
                targets.append(target)

            return targets

    def _one(self, target: Target, options: InstallOptions) -> dict[str, Any]:
        try:
            if target.problem:
                raise NotAdoptable(target.problem)

            outcome = self._install(target, options)
        except (ActionPlatformError, subprocess.CalledProcessError) as e:
            outcome = {"state": "failed", "reason": reason_of(e)}
        except Exception as e:
            log.exception("install on %s failed", target.name)
            outcome = {"state": "failed", "reason": reason_of(e)}

        result = {
            "app_id": target.id,
            "name": target.name,
            "skipped": False,
            "reason": None,
            "pull_request": None,
            "plan": None,
            **outcome,
        }
        log.info(
            "%s: %s%s",
            target.name,
            result["state"],
            f" ({result['reason']})" if result["reason"] else "",
        )
        self._record(target.id, result)

        return result

    def _install(self, target: Target, options: InstallOptions) -> dict[str, Any]:
        entry = self.registry.get(target.registry_id)

        if not entry.url:
            raise NotAdoptable("no remote to open a pull request on")

        with (
            auth.git_auth(target.credentials),
            tempfile.TemporaryDirectory(prefix="ap-install-") as tmp,
        ):
            root = Path(tmp) / "repository"
            repo = Repository.clone(entry.url, root)
            check_workspace(root)
            flow = wired.gitflow(repo)
            base = flow.resolve_base("chore")

            manifest = repo.attempt(["show", f"origin/{base}:{CONFIG_FILE}"])
            current = settings_of(manifest.stdout) if manifest.returncode == 0 else None
            changes = changes_of(current, options) if current is not None else []

            if current is not None and not changes:
                return {"state": "installed", "skipped": True, "settings": current}

            if repo.remote_branch_exists(options.branch):
                if target.pull_request:
                    return {
                        "state": "pr_open",
                        "skipped": True,
                        "pull_request": target.pull_request,
                    }

                raise NotAdoptable(
                    f"branch {options.branch} already exists on the remote with no open install pull request; delete it or pick another code"
                )

            repo.checkout_tracking(base)

            if current is not None:
                return self._update(target, options, repo, flow, base, current, changes)

            language = resolve_language(root, options.type, options.language)

            if (
                not language
                and not options.language
                and options.type not in LANGUAGE_OPTIONAL
            ):
                raise NotAdoptable(
                    "unknown language: pick one, or none to install without the quality config"
                )

            installer = wired.installer(
                root,
                type_=options.type,
                language=language or NONE,
                ci=options.ci,
                name=target.name,
            )

            if options.dry_run:
                return {
                    "state": "missing",
                    "plan": plan_view(installer.plan(), base, options.branch),
                }

            flow.start("chore", options.code, push=False)
            plan = installer.apply()
            without_hooks(repo)
            repo.add_all()
            repo.commit(MESSAGE)

            return self._opened(target, options, flow, root, plan, base, "install")

    def _update(
        self,
        target: Target,
        options: InstallOptions,
        repo: Repository,
        flow: Any,
        base: str,
        current: dict[str, str],
        changes: list[dict[str, str]],
    ) -> dict[str, Any]:
        """The app already has platform.toml: rewrite the changed [project] keys and let the installer add the files the new settings need, never overwriting one."""
        root = repo.path
        wanted = {**current, **{c["field"]: c["to"] for c in changes}}

        if not options.dry_run:
            flow.start("chore", options.code, push=False)

        Manifest(root / CONFIG_FILE).set_project({c["field"]: c["to"] for c in changes})
        installer = wired.installer(
            root,
            type_=wanted["type"] or options.type,
            language=wanted["language"] or NONE,
            ci=wanted["ci"] or None,
            name=target.name,
        )

        if options.dry_run:
            return {
                "state": "update",
                "settings": current,
                "plan": {
                    **plan_view(installer.plan(), base, options.branch),
                    "changes": changes,
                },
            }

        plan = installer.apply()
        without_hooks(repo)
        repo.add_all()
        repo.commit(UPDATE_MESSAGE)
        opened = self._opened(target, options, flow, root, plan, base, "update")
        opened["plan"]["changes"] = changes

        return opened

    def _opened(
        self,
        target: Target,
        options: InstallOptions,
        flow: Any,
        root: Path,
        plan: Plan,
        base: str,
        change: str,
    ) -> dict[str, Any]:
        config = auth.apply(Config.from_toml(root / CONFIG_FILE), target.credentials)
        ref = flow.open_pr(config=config)
        self._follow(target.registry_id, options.branch)

        return {
            "state": "pr_open",
            "change": change,
            "pull_request": {"number": ref.number, "url": ref.url},
            "plan": plan_view(plan, base, options.branch),
        }

    def _follow(self, registry_id: str, branch: str) -> None:
        """The app moves to the install branch, as after a commit from its page: its pending install files are in the pull request now."""
        if self.registry.drafts is not None:
            self.registry.drafts.clear(registry_id)

        self.registry.set_branch(registry_id, branch)

    def _record(self, app_id: str, result: dict[str, Any]) -> None:
        """An `update` dry run leaves the app `installed` with the settings its platform.toml declares now: nothing changed in the repository yet."""
        settings = result.get("settings")
        plan = {} if settings else result.get("plan") or {}
        declared = settings or plan
        pull_request = result.get("pull_request") or {}

        with self.database.session() as db:
            AdoptionStore(db).record(
                app_id,
                keep=bool(result.get("skipped") or settings),
                state="installed" if result["state"] == "update" else result["state"],
                reason=result.get("reason"),
                type=declared.get("type"),
                language=declared.get("language"),
                ci=declared.get("ci"),
                change=result.get("change"),
                version=plan.get("version"),
                branch=plan.get("branch"),
                pull_request_number=pull_request.get("number"),
                pull_request_url=pull_request.get("url"),
            )
