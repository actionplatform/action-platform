"""One /api/v1 call, decided: who calls, what it targets, whether it becomes a job, and the body the inner route receives — every database read of the gate, in one place, off the event loop."""

from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass, replace
from typing import Any

import tomllib

from action_platform.core.exception import ConfigError
from action_platform.core.flow.gitflow import STABLE
from action_platform.core.manifest.manifest import dump_toml
from action_platform.core.rollout import strategy as strategy_of, validate_safety
from action_platform.core.scopes import guarded
from app.core.access.rules import (
    NESTED,
    WORKSPACE_ROOTS,
    checks_itself,
    nested_app,
    project_listing,
)
from app.core.db.models import Project
from app.core.errors import Conflict, Frozen, Invalid, PasswordChangeRequired, Refused
from app.core.shared import people
from app.modules.governance import (
    ApprovalRequests,
    FreezesService,
    Held,
    Requester,
    Requirement,
)
from app.repositories.configuration.config_store import ConfigStore
from app.repositories.protection import ProtectionStore
from app.services.access.caller import Caller, resolve_caller
from app.services.access.directory import AccessDirectory
from app.services.access.enrich import credentials_for, enrich
from app.services.access.job_dispatcher import JobDispatcher, dry_run
from app.services.access.sessions import Attached, attach, record
from app.services.access.target import Authorizer, Target
from app.services.auth.service import AuthService
from app.services.configuration import ConfigGuard
from app.services.deploy_targets import guarded_changes
from app.services.jobs import JobQueue
from app.services.protection import enforce_of, stops_enforcing
from app.services.releases import ReadinessRequests
from app.services.scopes import ScopesService

ANY_PROJECT = "-"
DEPLOY_PATH = re.compile(r"^apps/[^/]+/deploy$")
RELEASE_PATH = re.compile(r"^apps/[^/]+/release$")
MERGE_PATH = re.compile(r"^apps/[^/]+/merge$")
MAX_REASON = 1000
MANIFEST_PATH = re.compile(r"^apps/[^/]+/manifest$")
CLOUD_PATH = re.compile(r"^apps/[^/]+/cloud$")
REWRITE_PATH = re.compile(r"^apps/[^/]+/(services|install)$")
HELD_SETTINGS = "the approval policy holds changes to this app's deploy targets and branch protection, and {what}: change them through Deploy targets or Branch protection, which open the request"

log = logging.getLogger(__name__)


def held_tables(config: dict) -> dict:
    """The deploy targets and branch protection of a configuration, as platform.toml renders them."""
    return tomllib.loads(
        dump_toml(
            {
                "deploy": config.get("deploy") or {},
                "protection": (config.get("gitflow") or {}).get("protection") or {},
            }
        )
    )


def settings_changed(before: dict, after: dict) -> bool:
    """Whether a configuration changes the deploy targets or branch protection the app settings policy holds."""
    return held_tables(before) != held_tables(after)


COMMIT_PATH = re.compile(r"^apps/[^/]+/commit$")


@dataclass
class Plan:
    target: Target
    body: bytes
    method: str
    allowed_registry_ids: set[str] | None = None
    credentials: dict[str, Any] | None = None
    path: str = ""
    nested: bool = False
    guard: ConfigGuard | None = None
    attached: Attached | None = None


class Queued(Exception):
    def __init__(
        self,
        job_id: str,
        approval: str | None = None,
        attached: Attached | None = None,
    ) -> None:
        self.job_id = job_id
        self.approval = approval
        self.attached = attached


class Planner:
    def __init__(self, state: Any) -> None:
        self.state = state

    def decide(
        self, headers: dict[str, str], method: str, path: str, body: bytes
    ) -> tuple[Caller, Plan | None, str | None]:
        """The caller, the plan for a workspace route (None for the directory routes, which check access themselves) and, for a project route written with `-`, the path with the app's own project."""
        with self.state.db.session() as db:
            auth = AuthService(db, self.state.secrets, self.state.verification_uri)
            caller = resolve_caller(headers, db, auth)
            db.commit()

            if caller is None:
                raise Refused(401, "unauthorized")

            if caller.session_token is not None and caller.user.must_change_password:
                raise PasswordChangeRequired()

            if caller.organization is None and not caller.all_organizations:
                raise Refused(403, "no organization")

            directory = AccessDirectory(db, self.state.sealer)
            nested = nested_app(method, path)
            listed = project_listing(method, path)

            if nested is not None:
                path = self._workspace_path(directory, *nested)

            if listed is not None:
                path = "apps"

            if checks_itself(method, path) or path.split("/")[0] not in WORKSPACE_ROOTS:
                return caller, None, self._project_path(directory, caller, path)

            authorizer = Authorizer(directory)
            target = authorizer.target(caller, method, path, headers)
            parsed = self._parse(method, body)
            attached = attach(db, caller, target, method, path, parsed)
            new_method = method

            if method == "GET" and path == "matrix" and target.organization is not None:
                new_method = "POST"
                parsed = {"sources": directory.source_specs_of(target.organization.id)}

            if (
                method == "POST"
                and DEPLOY_PATH.match(path)
                and target.app is not None
                and parsed is not None
            ):
                parsed["stage"] = parsed.get("scope") or parsed.get("stage") or ""
                parsed.pop("scope", None)

                if not parsed["stage"] or parsed["stage"] not in self._scope_names(
                    target.app
                ):
                    raise Invalid(
                        f"no scope {parsed['stage']!r}: create it under Deployments › Scopes"
                        if parsed["stage"]
                        else "a deploy names a scope — no scope, no deploy"
                    )

                self._strategy(parsed)
                asked = str(parsed.get("reason") or "").strip()
                self._forced(caller, target, parsed)

                hotfix = self._frozen(target, parsed)
                readiness = ReadinessRequests(self.state.db, JobQueue(self.state.db))
                readiness.assert_deployable(
                    target.app,
                    parsed.get("version"),
                    parsed["stage"],
                    bool(parsed.get("force")),
                    self._guarded(target.app, parsed["stage"]),
                    target.organization.id if target.organization else None,
                    caller.user.id,
                )

                if parsed.get("dry_run") is False and target.organization is not None:
                    readiness.ensure_checked(
                        target.organization.id,
                        target.app,
                        parsed.get("version"),
                        parsed["stage"],
                        caller.user.id,
                    )

                if hotfix:
                    self._hotfix_reason(parsed, asked)

            need = (
                self._approval(target, parsed)
                if method == "POST" and DEPLOY_PATH.match(path) and parsed is not None
                else None
            )

            if method == "PUT" and MANIFEST_PATH.match(path) and parsed is not None:
                self._keeps_protection(caller, target, parsed)
                self._keeps_production(caller, target, parsed)
                self._keeps_settings(target, parsed)
                self._keeps_frozen(target, parsed)

            if (
                method == "POST"
                and COMMIT_PATH.match(path)
                and parsed is not None
                and parsed.get("direct")
            ):
                self._direct(caller, target)

            if method in ("PUT", "POST") and CLOUD_PATH.match(path):
                self._release(caller, target, self._guarded_scopes(target.app))
                self._settings_held(target, "setting the cloud writes a deploy target")
                self._unfrozen(target, None, None, "setting the cloud")

            guard = (
                self._guard(caller, target, path.endswith("/services"))
                if method == "POST" and REWRITE_PATH.match(path)
                else None
            )

            if (
                method == "POST"
                and RELEASE_PATH.match(path)
                and parsed is not None
                and not dry_run(parsed)
            ):
                self._held(
                    attached, self._hold_release, caller, target, path, method, parsed
                )

            if (
                method == "POST"
                and MERGE_PATH.match(path)
                and parsed is not None
                and not dry_run(parsed)
            ):
                self._held(
                    attached, self._hold_merge, caller, target, path, method, parsed
                )

            job_id = JobDispatcher(JobQueue(self.state.db)).job_for(
                target.organization, target.app, caller, path, method, parsed
            )

            if job_id is not None:
                raise Queued(
                    job_id,
                    self._request(caller, target, parsed or {}, need, job_id)
                    if need is not None
                    else None,
                    attached,
                )

            if parsed is not None:
                parsed = enrich(
                    directory,
                    target.organization,
                    target.app,
                    path,
                    parsed,
                    target.rule,
                )

            credentials = (
                credentials_for(
                    directory,
                    target.organization,
                    target.app,
                    {},
                    target.rule.as_app,
                )
                if target.app is not None and target.organization is not None
                else None
            )

            if target.rule.imports and target.app is not None:
                directory.mark_synced(target.app)

            allowed = (
                authorizer.reach(caller, target.organization)
                if method == "GET" and path == "apps"
                else None
            )

            if listed not in (None, ANY_PROJECT) and allowed is not None:
                project = directory.db.get(Project, listed)

                if project is None or not caller.reaches(project):
                    raise Refused(404, "project not found")

                allowed &= directory.registry_ids_of(project.organization_id, listed)
            new_body = json.dumps(parsed).encode() if parsed is not None else b""

            return (
                caller,
                Plan(
                    target,
                    new_body,
                    new_method,
                    allowed,
                    credentials,
                    path,
                    nested is not None or listed is not None,
                    guard,
                    attached,
                ),
                None,
            )

    @staticmethod
    def _project_path(
        directory: AccessDirectory, caller: Caller, path: str
    ) -> str | None:
        """`projects/-/apps/<app>/...` with the project holding the app, when it is in an organization the caller belongs to; None otherwise, so the route answers as it always did."""
        found = NESTED.match(path)

        if found is None or found.group(1) != ANY_PROJECT:
            return None

        app_id, rest = found.group(2), found.group(3)
        held = directory.app_by_id(app_id) or directory.app_by_registry_id(app_id)

        if held is None or caller.member_of(held[1].organization_id) is None:
            return None

        return f"projects/{held[1].id}/apps/{held[0].id}" + (f"/{rest}" if rest else "")

    @staticmethod
    def _workspace_path(
        directory: AccessDirectory, project_id: str, app_id: str, rest: str | None
    ) -> str:
        app = directory.app(project_id, app_id) if project_id != ANY_PROJECT else None

        if app is None:
            found = directory.app_by_registry_id(app_id)

            if found is None and project_id == ANY_PROJECT:
                found = directory.app_by_id(app_id)

            app = (
                found[0] if found and project_id in (ANY_PROJECT, found[1].id) else None
            )

        if app is None:
            raise Refused(404, "app not found")

        return f"apps/{app.registry_id}" + (f"/{rest}" if rest else "")

    @staticmethod
    def _strategy(parsed: dict[str, Any]) -> None:
        """A deploy's strategy, its config and its safety, refused before anything is queued when they do not hold."""
        try:
            strategy_of(parsed.get("strategy")).validate(parsed.get("strategy_config"))
            validate_safety(parsed.get("safety"))
        except ConfigError as e:
            raise Invalid(str(e)) from e

    def _keeps_protection(self, caller: Caller, target: Target, parsed: dict) -> None:
        """A platform.toml that stops enforcing branch protection on an app enforced now takes `project.manage`, as the protection route does."""
        content = parsed.get("content")

        if target.app is None or target.project is None or not isinstance(content, str):
            return

        try:
            after = tomllib.loads(content)
        except tomllib.TOMLDecodeError:
            return

        with self.state.db.session() as db:
            default = ProtectionStore(db).default(target.project.organization_id)

        now = enforce_of(ConfigStore(self.state.db).get(target.app.registry_id))

        if not stops_enforcing(now, enforce_of(after), default):
            return

        ok, why = caller.may(target.project, "project.manage")

        if not ok:
            raise Refused(403, why)

    def _keeps_production(self, caller: Caller, target: Target, parsed: dict) -> None:
        """A platform.toml that adds, removes or edits a deploy target serving a scope of criticality medium or above, or changes the runtime while one does, takes `app.release`, as the deploy-target and runtime routes do."""
        content = parsed.get("content")

        if target.app is None or not isinstance(content, str):
            return

        try:
            after = tomllib.loads(content)
        except tomllib.TOMLDecodeError:
            return

        before = ConfigStore(self.state.db).get(target.app.registry_id) or {}

        self._release(
            caller,
            target,
            guarded_changes(self._guarded_scopes(target.app), before, after),
        )

    def _guard(
        self, caller: Caller, target: Target, stores: bool = False
    ) -> ConfigGuard | None:
        """For a route that rewrites the configuration from the clone: the check its new configuration passes against the stored one, as `PUT …/manifest` does; one that `stores` it straight away also waits for the app settings approval."""
        scopes = self._guarded_scopes(target.app)
        held = stores and self._holds_settings(target)
        frozen = stores and bool(self._holds(target))

        if not scopes and not held and not frozen:
            return None

        def guard(before: dict, after: dict) -> None:
            self._release(caller, target, guarded_changes(scopes, before, after))

            if held and settings_changed(before, after):
                raise Conflict(HELD_SETTINGS.format(what="this change rewrites them"))

            if frozen:
                self._unfrozen(target, before, after, "this change")

        return guard

    def _holds(self, target: Target) -> dict[str, Any]:
        if target.app is None or target.organization is None:
            return {}

        with self.state.db.session() as db:
            return FreezesService(db).holding(
                target.app,
                target.organization.id,
                ScopesService(db, ConfigStore(self.state.db)).of(target.app),
            )

    def _unfrozen(
        self, target: Target, before: dict | None, after: dict | None, change: str
    ) -> None:
        """A write of the deploy targets that changes one serving a scope a freeze holds now answers 409 (code `frozen`); with no configurations given, the write may change every target."""
        holds = self._holds(target)

        if not holds:
            return

        touched = (
            list(holds)
            if before is None or after is None
            else guarded_changes(list(holds), before, after, runtime=False)
        )
        FreezesService.keeps_targets(holds, touched, change)

    def _keeps_frozen(self, target: Target, parsed: dict) -> None:
        """A platform.toml whose deploy targets change one serving a scope a freeze holds now is refused until the freeze lifts."""
        content = parsed.get("content")

        if target.app is None or not isinstance(content, str):
            return

        try:
            after = tomllib.loads(content)
        except tomllib.TOMLDecodeError:
            return

        before = ConfigStore(self.state.db).get(target.app.registry_id) or {}
        self._unfrozen(target, before, after, "this platform.toml")

    def _holds_settings(self, target: Target) -> bool:
        if target.app is None or target.organization is None:
            return False

        return self._requests().holds(
            target.organization.id, target.app.project_id, "app_settings"
        )

    def _settings_held(self, target: Target, what: str) -> None:
        """A route that always writes the deploy targets is refused while the project's policy holds app settings changes."""
        if self._holds_settings(target):
            raise Conflict(HELD_SETTINGS.format(what=what))

    def _keeps_settings(self, target: Target, parsed: dict) -> None:
        """A platform.toml whose deploy targets or branch protection differ from the stored ones is refused while the project's policy holds app settings changes: the deploy-target and protection routes ask for the approval."""
        content = parsed.get("content")

        if target.app is None or not isinstance(content, str):
            return

        try:
            after = tomllib.loads(content)
        except tomllib.TOMLDecodeError:
            return

        before = ConfigStore(self.state.db).get(target.app.registry_id) or {}

        if settings_changed(before, after) and self._holds_settings(target):
            raise Conflict(HELD_SETTINGS.format(what="this platform.toml changes them"))

    @staticmethod
    def _release(caller: Caller, target: Target, scopes: list[str]) -> None:
        """A change that reaches scopes of criticality medium or above (`scopes`) needs app.release."""
        if not scopes:
            return

        if target.project is None:
            raise Refused(403, "a change to a production scope needs the app's project")

        ok, why = caller.may(target.project, "app.release")

        if not ok:
            raise Refused(
                403,
                f"this changes what {', '.join(scopes)} run (medium or above): {why}",
            )

    @staticmethod
    def _direct(caller: Caller, target: Target) -> None:
        """A commit put straight onto a protected branch, without a pull request, takes `app.release`."""
        if target.project is None:
            raise Refused(403, "a direct commit needs the app's project")

        ok, why = caller.may(target.project, "app.release")

        if not ok:
            raise Refused(403, f"a direct commit onto a protected branch: {why}")

    def _guarded_scopes(self, app: Any) -> list[str]:
        if app is None:
            return []

        with self.state.db.session() as db:
            return ScopesService(db, ConfigStore(self.state.db)).guarded(app)

    @staticmethod
    def _forced(caller: Caller, target: Target, parsed: dict) -> None:
        """A deploy forced past a blocked readiness, or skipping gates of the target's workflow, takes `project.manage` (an owner or admin, a maintainer of the project's team) and names its reason, kept on the deployment and its job."""
        skipped = parsed.get("skip_gates") or []

        if not parsed.get("force") and not skipped:
            parsed.pop("reason", None)

            return

        what = (
            "forcing a deploy past readiness"
            if parsed.get("force")
            else "skipping a gate"
        )

        if target.project is None:
            raise Refused(403, f"{what} needs the app's project")

        ok, why = caller.may(target.project, "project.manage")

        if not ok:
            raise Refused(403, f"{what}: {why}")

        reason = str(parsed.get("reason") or "").strip()

        if not reason:
            raise Invalid(
                "a forced deploy names its reason"
                if parsed.get("force")
                else "a deploy that skips a gate names its reason (--reason)"
            )

        parsed["reason"] = reason[:MAX_REASON]

    def _frozen(self, target: Target, parsed: dict) -> bool:
        """A deploy to a scope a freeze holds now fails the `scope.freeze` readiness check (409, code `frozen`), forced or not; a hotfix release passes (True), and `_approval` makes it wait for one."""
        if target.app is None or target.organization is None:
            return False

        stage = parsed["stage"]

        with self.state.db.session() as db:
            scope = ScopesService(db, ConfigStore(self.state.db)).get(target.app, stage)
            freezes = FreezesService(db)
            hold = freezes.hold(target.app, target.organization.id, scope.criticality)

            if hold is None:
                return False

            hotfix = freezes.is_hotfix(target.app, parsed.get("version"))

        if hotfix:
            return True

        check = hold.check(stage)
        forced = (
            " A forced deploy does not pass a freeze." if parsed.get("force") else ""
        )

        raise Frozen(
            f"{parsed.get('version') or 'this release'} is not deployable to {stage} — {check.id}: {check.detail}. {check.fix}.{forced}"
        )

    @staticmethod
    def _hotfix_reason(parsed: dict, asked: str) -> None:
        """A hotfix deployed during a freeze asks for an approval: it names the reason its approvers read, kept on the request."""
        if parsed.get("dry_run") is not False:
            return

        if not asked:
            raise Invalid(
                "a hotfix deployed during a freeze asks for an approval: name its reason"
            )

        parsed["reason"] = asked[:MAX_REASON]

    def _approval(self, target: Target, parsed: dict) -> Requirement | None:
        """Whether a deploy waits for an approval, decided by the scope's policy, a freeze that lets only a hotfix through, or the request; when it does its safety gets the approval step, whatever the request sent."""
        if (
            parsed.get("dry_run") is not False
            or target.app is None
            or target.organization is None
        ):
            return None

        with self.state.db.session() as db:
            scope = ScopesService(db, ConfigStore(self.state.db)).get(
                target.app, parsed["stage"]
            )
            need = self._requests().requirement(
                db,
                target.app,
                target.organization.id,
                parsed["stage"],
                scope.criticality,
                parsed.get("version"),
                parsed.get("safety"),
            )

        if need is not None:
            parsed["safety"] = need.safety

        return need

    def _hold_release(
        self, caller: Caller, target: Target, path: str, method: str, parsed: dict
    ) -> None:
        """A release the policy holds runs its dry run as the job, which opens the request; it answers 202 with the request."""
        app = target.app

        if app is None or target.organization is None:
            return

        branch = parsed.get("branch")
        self._hold(
            caller,
            target,
            Held(
                "release",
                target.organization.id,
                f"{app.name} release" + (f" from {branch}" if branch else ""),
                {"kind": "release", "payload": {}},
                {"branch": branch, "level": parsed.get("level") or "patch"},
                app.project_id,
                app.id,
            ),
            path,
            method,
            parsed,
        )

    def _hold_merge(
        self, caller: Caller, target: Target, path: str, method: str, parsed: dict
    ) -> None:
        """A merge into the stable branch the policy holds runs its dry run as the job, which opens the request; a pull request the platform has not imported yet is held by its merge job."""
        app = target.app

        if app is None or target.organization is None:
            return

        try:
            number = int(parsed.get("number") or 0)
        except (TypeError, ValueError):
            return

        base = self._requests().pull_base(app.id, number)

        if base not in STABLE:
            return

        self._hold(
            caller,
            target,
            Held(
                "merge",
                target.organization.id,
                f"{app.name} #{number} → {base}",
                {"kind": "merge", "payload": {}},
                {"number": number, "base": base},
                app.project_id,
                app.id,
            ),
            path,
            method,
            parsed,
        )

    def _hold(
        self,
        caller: Caller,
        target: Target,
        held: Held,
        path: str,
        method: str,
        parsed: dict,
    ) -> None:
        """When the policy holds the call: a request made by the caller, the dry run queued as its job (`Queued` with both); nothing otherwise."""
        requests = self._requests()

        if (
            target.app is None
            or target.organization is None
            or not requests.holds(held.organization_id, held.project_id, held.action)
        ):
            return

        dispatcher = JobDispatcher(JobQueue(self.state.db))
        payload = dispatcher.run_payload(
            target.organization, target.app, caller, path, method, parsed
        )
        kind = held.run["kind"]
        row = requests.hold(
            replace(held, run={"kind": kind, "payload": payload}),
            self._requester(caller),
            opened=False,
        )
        job_id = dispatcher.held(kind, payload, row.id)
        requests.track(row.id, job_id)

        raise Queued(job_id, row.id)

    @staticmethod
    def _requester(caller: Caller) -> Requester:
        """An agent session counts as the person who owns it."""
        return Requester(
            caller.user.id,
            people.label(caller.user),
            caller.client or ("token" if caller.token_id else "web"),
            caller.token_id is not None,
        )

    def _request(
        self,
        caller: Caller,
        target: Target,
        parsed: dict,
        need: Requirement,
        job_id: str,
    ) -> str | None:
        """The approval request of a deploy job just queued, made by the caller — an agent session counts as the person who owns it."""
        if target.app is None or target.organization is None:
            return None

        with self.state.db.session() as db:
            return (
                self._requests()
                .open(
                    db,
                    need,
                    target.app,
                    target.organization.id,
                    parsed["stage"],
                    parsed.get("version"),
                    job_id,
                    self._requester(caller),
                    parsed,
                )
                .id
            )

    def _requests(self) -> ApprovalRequests:
        return ApprovalRequests(self.state.db, JobQueue(self.state.db))

    def _guarded(self, app: Any, stage: str) -> bool:
        with self.state.db.session() as db:
            scope = ScopesService(db, ConfigStore(self.state.db)).get(app, stage)

            return guarded(scope.criticality)

    def _scope_names(self, app: Any) -> list[str]:
        with self.state.db.session() as db:
            return ScopesService(db, ConfigStore(self.state.db)).names(app)

    @staticmethod
    def _parse(method: str, body: bytes) -> dict | None:
        if method in ("GET", "HEAD"):
            return None

        try:
            parsed = json.loads(body) if body else {}
        except ValueError as e:
            raise Refused(400, "body is not valid JSON") from e

        if not isinstance(parsed, dict):
            raise Refused(400, "body must be a JSON object")

        return parsed

    def audit(self, plan: Plan, caller: Caller, method: str, answer: bytes) -> None:
        kind = plan.target.rule.audit

        if kind is None or plan.target.app is None or plan.target.organization is None:
            return

        try:
            result = json.loads(answer) if answer else None
            body = json.loads(plan.body) if plan.body else {}
        except ValueError:
            result, body = None, {}

        JobDispatcher(JobQueue(self.state.db)).audit(
            plan.target.organization,
            plan.target.app,
            caller,
            kind,
            plan.path,
            method,
            body if isinstance(body, dict) else {},
            result,
        )

    @staticmethod
    def _held(attached: Attached | None, hold: Any, *args: Any) -> None:
        try:
            hold(*args)
        except Queued as e:
            e.attached = attached

            raise

    def record_session(
        self,
        attached: Attached,
        answer: bytes | dict | None,
        status: str = "done",
        detail: str | None = None,
    ) -> None:
        """Attach a git-flow call that succeeded or queued its job to the session it named."""
        try:
            found = (
                json.loads(answer) if isinstance(answer, bytes) and answer else answer
            )
        except ValueError:
            found = None

        try:
            with self.state.db.session() as db:
                record(
                    db,
                    attached,
                    found if isinstance(found, dict) else None,
                    status,
                    detail,
                )
        except Exception:
            log.warning("agent session event not recorded", exc_info=True)

    def import_later(self, plan: Plan, caller: Caller, path: str, method: str) -> None:
        if plan.target.app is None or plan.target.organization is None:
            return

        JobDispatcher(JobQueue(self.state.db)).import_later(
            plan.target.organization, plan.target.app, caller, path, method
        )
