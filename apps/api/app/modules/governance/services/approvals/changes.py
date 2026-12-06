"""Changes the approval policy holds before they happen: who is in a team and with which role, which team owns a project, an app's scopes, deploy targets and branch protection. Each request keeps the value it replaces and the one it sets; on approval the change runs as it was shown."""

from __future__ import annotations

import logging
from collections.abc import Callable
from typing import Any

from action_platform.core.service_access import AccessError
from action_platform.providers.access.github import (
    RepoSettingsChange,
    RepoSettingsPlan,
)
from app.core.db.models import App
from app.core.errors import Invalid, NotFound
from app.core.shared import people
from app.modules.governance.kinds import ApprovalJob
from app.modules.governance.models import ApprovalRequest
from app.modules.governance.repositories.approvals import RequestStore
from app.modules.governance.services.approvals.basis import current
from app.modules.governance.services.approvals.requests import (
    ApprovalRequests,
    Held,
    Requester,
)
from app.modules.governance.services.freezes import FreezesService
from app.repositories.configuration.config_store import ConfigStore
from app.repositories.projects import ProjectsRepository
from app.repositories.workspace.registry import Registry
from app.repositories.workspace.source import get_registry
from app.schemas.deploy_targets import DeployTargetRequest
from app.services.deploy_targets import DeployTargetsService
from app.services.jobs import JobQueue
from app.services.jobs.kinds import Kind
from app.services.organization import OrganizationDirectory
from app.services.protection import ProtectionService
from app.services.protection.sweep import reconcile_payload
from app.services.scopes import ScopesService
from app.services.service_access.hosts import checks_for
from app.services.workspace.app_context import AppContext
from app.services.workspace.snapshot import SnapshotService

TEAM = "team_membership"
SETTINGS = "app_settings"
REPOS = "repo_settings"
REPO_OP = "repo_settings.set"
log = logging.getLogger("action_platform.approvals")
SCOPE_OPS = ("scope.create", "scope.update", "scope.delete")
TARGET_OPS = ("target.add", "target.update", "target.remove")


class HeldChanges:
    def __init__(self, requests: ApprovalRequests) -> None:
        self.requests = requests
        self.database = requests.database

    def team_member(
        self,
        organization_id: str,
        team_id: str,
        user_id: str,
        role: str | None,
        requester: Requester,
        seated: bool = False,
    ) -> ApprovalRequest | None:
        """Hold adding `user_id` to the team with `role`, changing their role (`seated`: only theirs), or (`role` None) removing them, when the organization's policy holds team membership changes; None when it does not, or when nothing would change."""
        if not self.requests.holds(organization_id, None, TEAM):
            return None

        with self.database.session() as db:
            store = RequestStore(db)
            team = store.team(organization_id, team_id)
            user = store.user(user_id)

            if team is None:
                raise NotFound("team not found")

            if user is None:
                raise NotFound("member not found")

            before = store.team_role(team_id, user_id)
            team_name, user_name = team.name, people.label(user) or user.id

        if seated and before is None:
            raise Invalid("not a member of the team")

        if before == role:
            return None

        if role is None:
            op, verb = "team.remove", f"Remove {user_name} from {team_name}"
        elif before is None:
            op, verb = "team.add", f"Add {user_name} to {team_name} as {role}"
        else:
            op, verb = "team.role", f"{user_name} in {team_name}: {before} → {role}"

        change = {"op": op, "team_id": team_id, "user_id": user_id, "role": role}

        return self.requests.hold(
            Held(
                TEAM,
                organization_id,
                verb,
                self._run(organization_id, change),
                {
                    "change": op,
                    "team": {"id": team_id, "name": team_name},
                    "member": {"id": user_id, "name": user_name},
                    "before": before,
                    "after": role,
                },
                team_id=team_id,
            ),
            requester,
        )

    def repo_settings(
        self,
        organization_id: str,
        plan: RepoSettingsPlan,
        change: RepoSettingsChange,
        requester: Requester,
    ) -> ApprovalRequest | None:
        """Hold turning `change` on across the repositories `plan` lists, when the organization's policy holds repository settings changes; None when it does not, or when no repository would change."""
        if not plan.repos or not self.requests.holds(organization_id, None, REPOS):
            return None

        names = [r.repo for r in plan.repos]
        what = ", ".join(
            f"{k} {'on' if v else 'off'}" for k, v in change.fields().items()
        )
        run = {
            "op": REPO_OP,
            "host": plan.host,
            "set": change.fields(),
            "repos": names,
        }

        return self.requests.hold(
            Held(
                REPOS,
                organization_id,
                f"{what} on {len(names)} repositories of {plan.org}",
                self._run(organization_id, run),
                {
                    "change": REPO_OP,
                    "host": plan.host,
                    "org": plan.org,
                    "set": change.fields(),
                    "repos": [r.model_dump() for r in plan.repos],
                },
            ),
            requester,
        )

    def project_team(
        self,
        organization_id: str,
        project_id: str,
        team_id: str | None,
        requester: Requester,
    ) -> ApprovalRequest | None:
        """Hold giving the project to `team_id` (None: to no team) when the project's policy holds team membership changes; its current team approves, or the organization's owners and admins when it has none."""
        with self.database.session() as db:
            store = RequestStore(db)
            project = store.project(project_id)

            if project is None or project.organization_id != organization_id:
                raise NotFound("project not found")

            team = store.team(organization_id, team_id)

            if team_id and team is None:
                raise NotFound("team not found")

            before = project.team_id
            old = store.team(organization_id, before)
            names = {
                "project": project.name,
                "before": old.name if old is not None else None,
                "after": team.name if team is not None else None,
            }

        if before == (team_id or None) or not self.requests.holds(
            organization_id, project_id, TEAM
        ):
            return None

        change = {"op": "project.team", "project_id": project_id, "team_id": team_id}

        return self.requests.hold(
            Held(
                TEAM,
                organization_id,
                f"{names['project']}: owned by {names['after'] or 'no team'}",
                self._run(organization_id, change),
                {
                    "change": "project.team",
                    "project": {"id": project_id, "name": names["project"]},
                    "before": before,
                    "after": team_id or None,
                    "before_name": names["before"],
                    "after_name": names["after"],
                },
                project_id=project_id,
            ),
            requester,
        )

    def app_setting(
        self,
        organization_id: str,
        app: App,
        op: str,
        name: str | None,
        after: Any,
        requester: Requester,
    ) -> ApprovalRequest | None:
        """Hold a change to one of the app's settings — a scope (`scope.create`, `scope.update`, `scope.delete`), a deploy target (`target.add`, `target.update`, `target.remove`) or branch protection (`protection.set`) — when its project's policy holds app settings changes. `name` is the scope or target, `after` the body that sets it (None to remove it, `enforce` for protection)."""
        if not self.requests.holds(organization_id, app.project_id, SETTINGS):
            return None

        change = {
            "op": op,
            "app_id": app.id,
            "name": name,
            "after": after,
            "requester_id": requester.user_id,
            "actor": requester.name,
        }

        with self.database.session() as db:
            before = current(RequestStore(db), change)

        if before is None and op in ("target.update", "target.remove"):
            raise NotFound(f"no deploy target named {name!r}")

        what = (
            "branch protection: "
            + {True: "enforced", False: "off"}.get(after, "organization default")
            if op == "protection.set"
            else {
                "scope.create": f"add scope {name}",
                "scope.update": f"change scope {name}",
                "scope.delete": f"remove scope {name}",
                "target.add": f"add deploy target {name}",
                "target.update": f"change deploy target {name}",
                "target.remove": f"remove deploy target {name}",
            }[op]
        )

        return self.requests.hold(
            Held(
                SETTINGS,
                organization_id,
                f"{app.name}: {what}",
                self._run(organization_id, change),
                {
                    "change": op,
                    "app": {"id": app.id, "name": app.name},
                    "name": name,
                    "before": before,
                    "after": after,
                },
                project_id=app.project_id,
                app_id=app.id,
            ),
            requester,
        )

    @staticmethod
    def _run(organization_id: str, change: dict[str, Any]) -> dict[str, Any]:
        return {
            "kind": ApprovalJob.RUN,
            "payload": {"organization_id": organization_id, "change": change},
        }


class ChangeRunner:
    """Runs the change an approved request holds, exactly as it was shown."""

    def __init__(
        self,
        database: Any,
        sealer: Any = None,
        registry: Registry | None = None,
        configs: ConfigStore | None = None,
        queue: JobQueue | None = None,
    ) -> None:
        self.database = database
        self.sealer = sealer
        self.registry = registry
        self.configs = configs or ConfigStore(database)
        self.queue = queue or JobQueue(database)

    def apply(
        self,
        organization_id: str,
        change: dict[str, Any],
        done: Callable[[dict[str, Any]], None],
        approval: str | None = None,
    ) -> dict[str, Any]:
        """Run `change`; `done` hears of it once it is written, before what follows it (a new snapshot of the app, the protection job), which never undoes it. `approval` is the request that asked for it: a team change is recorded as its requester's, approved."""
        op = change.get("op")
        follow: Callable[[], None] | None = None

        if op == REPO_OP:
            return self._repos(organization_id, change, done)

        if op in SCOPE_OPS or op in TARGET_OPS or op == "protection.set":
            follow = self._setting(organization_id, change)
        else:
            self._team(organization_id, change, approval)

        with self.database.session() as db:
            result = {"change": op, "now": current(RequestStore(db), change)}

        done(result)

        if follow is not None:
            try:
                follow()
            except Exception:
                log.warning("after the approved %s", op, exc_info=True)

        return result

    def _repos(
        self,
        organization_id: str,
        change: dict[str, Any],
        done: Callable[[dict[str, Any]], None],
    ) -> dict[str, Any]:
        checks = checks_for(
            self.database, self.sealer, organization_id, change.get("host")
        )
        wanted = RepoSettingsChange(**change["set"])
        changed: list[str] = []
        errors: dict[str, str] = {}

        for name in change["repos"]:
            plan = checks.set_repo_settings(wanted, name)
            errors.update(plan.errors)
            changed.extend(r.repo for r in plan.repos if r.repo not in plan.errors)

        if errors and not changed:
            raise AccessError(
                "; ".join(f"{repo}: {why}" for repo, why in errors.items())
            )

        result = {
            "change": REPO_OP,
            "now": {"changed": sorted(changed), "errors": errors},
        }
        done(result)

        return result

    def _team(
        self, organization_id: str, change: dict[str, Any], approval: str | None
    ) -> None:
        op = change.get("op")

        with self.database.session() as db:
            teams = OrganizationDirectory(db)
            request = RequestStore(db).get(approval) if approval else None
            requester = request.requested_by if request is not None else None

            if op in ("team.add", "team.role"):
                teams.seat_in_team(
                    organization_id,
                    change["team_id"],
                    change["user_id"],
                    change["role"],
                    requester,
                    approval,
                )
            elif op == "team.remove":
                teams.unseat_from_team(
                    organization_id,
                    change["team_id"],
                    change["user_id"],
                    requester,
                    approval,
                )
            elif op == "project.team":
                ProjectsRepository(db).assign_project_team(
                    organization_id, change["project_id"], change["team_id"]
                )
            else:
                raise Invalid(f"no change {op!r} to run")

    def _setting(
        self, organization_id: str, change: dict[str, Any]
    ) -> Callable[[], None] | None:
        op, name, after = change["op"], change.get("name"), change.get("after")

        with self.database.session() as db:
            app = RequestStore(db).app(change["app_id"])

            if app is None:
                raise NotFound("app not found")

            db.expunge(app)

        if op in SCOPE_OPS:
            self._scope(
                organization_id, app, op, str(name), after, change.get("requester_id")
            )

            return None

        if op in TARGET_OPS:
            return self._target(organization_id, app, op, str(name), after)

        return self._protection(organization_id, app, after, change)

    def _scope(
        self,
        organization_id: str,
        app: App,
        op: str,
        name: str,
        after: Any,
        user_id: str | None,
    ) -> None:
        with self.database.session() as db:
            scopes = ScopesService(db, self.configs)

            if op != "scope.create":
                FreezesService(db).keeps(
                    app,
                    organization_id,
                    name,
                    scopes.get(app, name).criticality,
                    (dict(after or {}).get("criticality") or "low")
                    if op == "scope.update"
                    else None,
                )

            if op == "scope.create":
                scopes.create(app, dict(after or {}), user_id)
            elif op == "scope.update":
                scopes.update(app, name, dict(after or {}))
            else:
                live = (
                    self.queue.live_deploy(app.id, name) is not None
                    or self.queue.held_rollout(app.id, name) is not None
                )
                scopes.delete(app, name, live=live)

    def _target(
        self, organization_id: str, app: App, op: str, name: str, after: Any
    ) -> Callable[[], None]:
        registry = self.registry or get_registry()

        with self.database.session() as db:
            targets = DeployTargetsService(registry, self.configs, db)
            targets.unfrozen(
                app,
                organization_id,
                {
                    "target.add": f"adding deploy target {name}",
                    "target.update": f"changing deploy target {name}",
                    "target.remove": f"removing deploy target {name}",
                }[op],
                None if op == "target.add" else name,
                None
                if op == "target.remove"
                else DeployTargetRequest(**(after or {})).stages,
            )

            if op == "target.add":
                targets.add(app, DeployTargetRequest(**(after or {})))
            elif op == "target.update":
                targets.update(app, name, DeployTargetRequest(**(after or {})))
            else:
                targets.remove(app, name)

        def snapshot() -> None:
            SnapshotService(registry, self.configs).take(app.registry_id)

        return snapshot

    def _protection(
        self, organization_id: str, app: App, enforce: Any, change: dict[str, Any]
    ) -> Callable[[], None] | None:
        registry = self.registry or get_registry()
        actor = str(change.get("actor") or "approval")
        view = ProtectionService(
            self.database.session, self.sealer, AppContext(registry, self.configs)
        ).set_enforce(organization_id, app, enforce, actor)

        if not view.get("enforce"):
            return None

        def apply() -> None:
            self.queue.enqueue(
                Kind.PROTECTION,
                {
                    **reconcile_payload(
                        organization_id, app.id, app.registry_id, "apply"
                    ),
                    "actor": actor,
                },
                organization_id=organization_id,
                app_id=app.id,
                dedupe_key="apply",
            )

        return apply
