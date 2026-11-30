"""Approval requests: opened when a covered action is asked for, decided by the people the policy resolved to, cancelled when what was shown changes, expired when nobody answers."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta
from typing import Any

from action_platform.core.release.tags import normalize_tag, split_tag
from action_platform.core.release.versioning import Version
from action_platform.core.rollout import validate_safety
from app.core.db import DbSession
from app.core.db.database import Database
from app.core.db.models import App, Project
from app.core.db.models.deployments import SHIPPED_STATUSES
from app.core.errors import Conflict, Forbidden, NotFound
from app.core.shared import people
from app.core.shared.clock import now
from app.modules.governance.models import ApprovalRequest
from app.modules.governance.repositories.approvals import RequestStore, loads
from app.modules.governance.services.approvals.basis import moved
from app.modules.governance.services.approvals.catalog import (
    BY_ID,
    deploy_action,
    expires_hours,
)
from app.modules.governance.services.approvals.notices import (
    CANCELLED,
    DECIDED,
    EXECUTED,
    EXPIRING,
    REMIND_BEFORE,
    REQUESTED,
    ApprovalNotices,
)
from app.modules.governance.services.approvals.policies import PolicyService
from app.modules.governance.services.approvals.resolver import (
    ESCALATION,
    Resolution,
    Rule,
    eligible,
    may_decide,
)
from app.modules.governance.services.freezes import FreezesService, held_for_approval
from app.repositories.releases import ReadinessStore, verdict
from app.services.deployments import FINISHED, Rollout
from app.services.organization import AuditKind, AuditTrail

PENDING = "pending"
APPROVED = "approved"
HISTORY = (APPROVED, "rejected", "expired", "cancelled")
DEPLOYS = ("deploy", "rollback")
MAX_DETAIL = 500
STATUSES = (PENDING, *HISTORY)
MAX_NOTE = 2000


@dataclass(frozen=True)
class Requester:
    """Who asked: the person, or the agent session (an MCP or CLI token) acting for them, which counts as them."""

    user_id: str | None
    name: str | None
    via: str | None
    agent: bool


@dataclass(frozen=True)
class Requirement:
    """A deploy that waits for an approval: the policy row it answers to, why it waits, and the safety that puts the approval step in its plan."""

    action: str
    criticality: str
    rollback: bool
    enabled: bool
    held: bool
    asked: bool
    safety: dict[str, Any]


@dataclass(frozen=True)
class Held:
    """A call a policy holds: the row it answers to, where it acts, what its approvers see (`shown`) and the job that runs once they approve (`run`: `kind` and `payload`)."""

    action: str
    organization_id: str
    title: str
    run: dict[str, Any]
    shown: dict[str, Any]
    project_id: str | None = None
    app_id: str | None = None
    team_id: str | None = None
    version: str | None = None


def timeline(kind: str, at: Any, payload: dict[str, Any]) -> dict[str, Any]:
    """One event of a request as its timeline shows it: when, the status it left the request in, and for `approval.executed` the outcome and job."""
    execution = payload.get("execution") or {}

    return {
        "kind": kind,
        "at": at,
        "status": (payload.get("request") or {}).get("status"),
        "outcome": execution.get("outcome"),
        "job": execution.get("job"),
        "detail": execution.get("detail"),
    }


def older(version: str | None, live: str | None) -> bool:
    """Whether `version` is an earlier release than `live`."""
    if not version or not live:
        return False

    try:
        wanted = Version.parse(split_tag(normalize_tag(version))[1])
        current = Version.parse(split_tag(normalize_tag(live))[1])
    except ValueError:
        return False

    return wanted < current


def fingerprint(
    store: RequestStore, app: App, stage: str, version: str | None
) -> dict[str, Any]:
    """What an approver is shown that can change under them: the release's commit, the newest release, the newest commit of the branch, the readiness for the scope."""
    release = store.release(app.id, version) if version else None
    readiness = store.readiness(release.id, stage) if release is not None else None
    checks = ReadinessStore.checks_of(readiness) if readiness is not None else []

    return {
        "tag": release.tag if release is not None else None,
        "sha": release.sha if release is not None else None,
        "newest_release": (
            store.newest_release(app.id, split_tag(release.tag)[0])
            if release is not None
            else None
        ),
        "head": store.head(app.registry_id),
        "readiness": {
            "verdict": verdict(readiness) if readiness is not None else "pending",
            "failing": sorted(
                str(c.get("id") or c.get("name") or "")
                for c in checks
                if not c.get("ok", True) and c.get("severity", "error") != "warning"
            ),
            "checks": checks,
        },
    }


def changed(before: dict[str, Any], after: dict[str, Any], stage: str) -> str | None:
    """Why what the approvers were shown no longer holds; None when it still does."""
    tag = before.get("tag") or "the release"

    if before.get("sha") and after.get("sha") and before["sha"] != after["sha"]:
        return f"{tag} now points at another commit"

    if before.get("newest_release") and after.get("newest_release") not in (
        None,
        before["newest_release"],
    ):
        return f"a new release was cut: {after['newest_release']}"

    if before.get("head") and after.get("head") and before["head"] != after["head"]:
        return "a new commit landed on the app's branch"

    was, now_ = before.get("readiness") or {}, after.get("readiness") or {}
    decided = ("ok", "blocked")

    if (
        was.get("verdict") in decided
        and now_.get("verdict") in decided
        and (was["verdict"], was.get("failing"))
        != (now_["verdict"], now_.get("failing"))
    ):
        return (
            f"the readiness of {tag} for {stage} changed: it is {now_['verdict']} now"
        )

    return None


class ApprovalRequests:
    def __init__(
        self, database: Database, queue: Any, notices: ApprovalNotices | None = None
    ) -> None:
        self.database = database
        self.queue = queue
        self.notices = notices or ApprovalNotices(database, queue)

    def requirement(
        self,
        db: DbSession,
        app: App,
        organization_id: str,
        stage: str,
        criticality: str,
        version: str | None,
        safety: dict[str, Any] | None,
    ) -> Requirement | None:
        """Whether a deploy of `version` to `stage` waits for an approval: the policy of the scope's criticality (or of a rollback) asks for it, a freeze holds the scope and lets only a hotfix through, or the request asked for one. A request never takes an approval away."""
        store = RequestStore(db)
        rollback = older(version, store.live_version(app.id, stage))
        action = deploy_action(criticality, rollback)
        rule = PolicyService(db).effective(organization_id, app.project_id).rule(action)
        freezes = FreezesService(db)
        held = freezes.hold(
            app, organization_id, criticality
        ) is not None and freezes.is_hotfix(app, version)
        asked = bool(validate_safety(safety)["manual_approval"])

        if not (rule.enabled or held or asked):
            return None

        return Requirement(
            action,
            criticality,
            rollback,
            rule.enabled,
            held,
            asked,
            held_for_approval(safety)
            if rule.enabled or held
            else validate_safety(safety),
        )

    def open(
        self,
        db: DbSession,
        need: Requirement,
        app: App,
        organization_id: str,
        stage: str,
        version: str | None,
        job_id: str,
        requester: Requester,
        body: dict[str, Any],
    ) -> ApprovalRequest:
        """The request for a deploy job: the approvers the policy resolves to now, kept with the policy as it is now."""
        store = RequestStore(db)
        project = store.project(app.project_id)

        if project is None:
            raise NotFound("project not found")

        service = PolicyService(db)
        policy = service.effective(organization_id, project.id)
        rule = policy.rule(need.action)
        found = service.resolve(project, rule)
        hours = expires_hours(
            need.action, need.criticality, policy.expires_hours(need.action)
        )
        kind = BY_ID[need.action].kind
        live = store.live_version(app.id, stage)
        shown = version or "the head release"

        return store.create(
            {
                "organization_id": organization_id,
                "project_id": project.id,
                "app_id": app.id,
                "kind": kind,
                "action": need.action,
                "scope": stage,
                "criticality": need.criticality,
                "version": version,
                "title": f"{app.name} {shown} → {stage}",
                "requested_by": requester.user_id,
                "requested_via": requester.via,
                "agent": requester.agent,
                "job_id": job_id,
                "body": {k: v for k, v in body.items() if k != "credentials"},
                "snapshot": {
                    **fingerprint(store, app, stage, version),
                    "live_version": live,
                    "dry_run": None,
                    "deployments": [],
                    "reason": (str(body.get("reason") or "").strip() or None)
                    if need.held
                    else None,
                },
                "policy": {
                    **policy.snapshot(need.action),
                    "escalated": found.escalated,
                    "held_by_freeze": need.held,
                    "asked_by_request": need.asked,
                    "rollback": need.rollback,
                    "warnings": [w.code for w in found.warnings],
                },
                "approvers": [a.as_dict() for a in found.approvers],
                "required": rule.required,
                "expires_at": now() + timedelta(hours=hours),
            }
        )

    def holds(self, organization_id: str, project_id: str | None, action: str) -> bool:
        """Whether the policy that applies to `project_id` (the organization's with none) holds `action` for an approval."""
        with self.database.session() as db:
            return (
                PolicyService(db)
                .effective(organization_id, project_id)
                .rule(action)
                .enabled
            )

    def hold(
        self, held: Held, requester: Requester, opened: bool = True
    ) -> ApprovalRequest:
        """The request for a call the policy holds, with the approvers it resolves to now; `opened` False waits for the job that shows its dry run (`show`)."""
        with self.database.session() as db:
            store = RequestStore(db)
            service = PolicyService(db)
            policy = service.effective(held.organization_id, held.project_id)
            rule = policy.rule(held.action)
            found = self._resolved(store, service, held, rule)
            row = store.create(
                {
                    "organization_id": held.organization_id,
                    "project_id": held.project_id,
                    "app_id": held.app_id,
                    "kind": BY_ID[held.action].kind,
                    "action": held.action,
                    "version": held.version,
                    "title": held.title,
                    "requested_by": requester.user_id,
                    "requested_via": requester.via,
                    "agent": requester.agent,
                    "body": held.run,
                    "snapshot": held.shown,
                    "policy": {
                        **policy.snapshot(held.action),
                        "escalated": found.escalated,
                        "team_id": held.team_id,
                        "warnings": [w.code for w in found.warnings],
                    },
                    "approvers": [a.as_dict() for a in found.approvers],
                    "required": rule.required,
                    "expires_at": now()
                    + timedelta(
                        hours=expires_hours(
                            held.action, None, policy.expires_hours(held.action)
                        )
                    ),
                    "opened_at": now() if opened else None,
                }
            )
            db.expunge(row)

        if opened:
            self.notices.emit(row.id, REQUESTED)

        return row

    @staticmethod
    def _resolved(
        store: RequestStore, service: PolicyService, held: Held, rule: Rule
    ) -> Resolution:
        project = store.project(held.project_id)

        if project is not None:
            return service.resolve(project, rule)

        return service.resolve_on(held.organization_id, held.team_id, rule)

    def moved(self, request_id: str) -> str | None:
        """Why what the request showed no longer holds; None while it does."""
        with self.database.session() as db:
            store = RequestStore(db)
            row = store.get(request_id)

            return moved(store, row) if row is not None else None

    def pull_base(self, app_id: str, number: int) -> str | None:
        with self.database.session() as db:
            return RequestStore(db).pull_base(app_id, number)

    def track(self, request_id: str, job_id: str) -> None:
        with self.database.session() as db:
            row = RequestStore(db).lock(request_id)

            if row is not None:
                row.job_id = job_id

    def show(
        self,
        request_id: str,
        shown: dict[str, Any],
        title: str | None = None,
        version: str | None = None,
    ) -> None:
        """What the job that holds a call learnt in its dry run, kept on the request, which opens with it."""
        with self.database.session() as db:
            store = RequestStore(db)
            row = store.lock(request_id)

            if row is None or row.status != PENDING:
                return

            opening = row.opened_at is None
            row.opened_at = row.opened_at or now()
            row.title = title or row.title
            row.version = version or row.version
            store.update_snapshot(row, {**loads(row.snapshot, {}), **shown})

        if opening:
            self.notices.emit(request_id, REQUESTED)

    def approved(self, request_id: str) -> ApprovalRequest | None:
        """The request when it was approved and still waits to run; None otherwise."""
        with self.database.session() as db:
            row = RequestStore(db).get(request_id)

            if row is None or row.status != APPROVED:
                return None

            if loads(row.snapshot, {}).get("outcome") is not None:
                return None

            db.expunge(row)

            return row

    def ran(self, request_id: str, outcome: dict[str, Any] | None) -> None:
        """What running an approved request did, kept on it; None clears it for a run the worker tries again."""
        with self.database.session() as db:
            store = RequestStore(db)
            row = store.lock(request_id)

            if row is None:
                return

            snapshot = {
                k: v for k, v in loads(row.snapshot, {}).items() if k != "outcome"
            }
            store.update_snapshot(
                row, {**snapshot, "outcome": outcome} if outcome else snapshot
            )

    def executed(
        self, request_id: str, ok: bool, job: str | None, detail: str | None = None
    ) -> bool:
        """An approved request whose call ran: `approval.executed` with its outcome and job, once, on the request and in the organization's audit trail; whether it was recorded now."""
        outcome = "ok" if ok else "failed"
        detail = detail[:MAX_DETAIL] if detail else None
        execution = {
            k: v
            for k, v in {"outcome": outcome, "job": job, "detail": detail}.items()
            if v is not None
        }

        with self.database.session() as db:
            store = RequestStore(db)
            row = store.lock(request_id)

            if row is None or row.status != APPROVED:
                return False

            snapshot = loads(row.snapshot, {})

            if snapshot.get("executed") is not None:
                return False

            store.update_snapshot(row, {**snapshot, "executed": {"ok": ok, "job": job}})
            AuditTrail(db).record(
                row.organization_id,
                AuditKind.APPROVAL_EXECUTED,
                row.requested_by,
                row.title,
                request=row.id,
                request_kind=row.kind,
                outcome=outcome,
                job=job,
                detail=detail,
            )

        self.notices.emit(request_id, EXECUTED, {"execution": execution})

        return True

    def deployed(self, deployment_id: str) -> None:
        """The deploy an approved request held, once every deployment of its job ended: executed, ok when each one shipped."""
        with self.database.session() as db:
            job_id = RequestStore(db).job_of_deployment(deployment_id)

        self.deployed_job(job_id)

    def unreported(self, since: timedelta = timedelta(days=7)) -> int:
        """Report the approved deploys whose deployments ended without a step (aborted, settled by the queue); how many were reported now."""
        with self.database.session() as db:
            jobs = [
                (r.job_id, loads(r.snapshot, {}).get("executed") is None)
                for r in RequestStore(db).approved_deploys(now() - since)
            ]

        return sum(1 for job, missing in jobs if missing and self.deployed_job(job))

    def deployed_job(self, job_id: str | None) -> bool:
        with self.database.session() as db:
            store = RequestStore(db)
            row = store.for_job(job_id)

            if row is None or row.kind not in DEPLOYS or row.status != APPROVED:
                return False

            ended = [(d.target, d.status) for d in store.deployments_of_job(job_id)]
            request_id = row.id

        if not ended or any(status not in FINISHED for _, status in ended):
            return False

        return self.executed(
            request_id,
            all(status in SHIPPED_STATUSES for _, status in ended),
            job_id,
            ", ".join(f"{target}: {status}" for target, status in ended),
        )

    def void(self, request_id: str, reason: str) -> None:
        """A pending or approved request whose call can no longer run as shown: cancelled, and the requester asks again."""
        with self.database.session() as db:
            store = RequestStore(db)
            row = store.lock(request_id)

            if row is None or row.status not in (PENDING, APPROVED):
                return

            store.settle(row, "cancelled", reason)

        self.notices.emit(request_id, CANCELLED)

    def attach(
        self,
        job_id: str | None,
        version: str | None,
        dry_run: list[dict[str, Any]] | dict[str, Any],
    ) -> ApprovalRequest | None:
        """What the deploy job learnt before its first step: the version it ships, its dry run and its deployments; the request is open from then on."""
        with self.database.session() as db:
            store = RequestStore(db)
            row = store.for_job(job_id)

            if row is None:
                return None

            snapshot = loads(row.snapshot, {})
            app = store.app(row.app_id)

            if version and not row.version and app is not None:
                row.version = version
                row.title = f"{app.name} {version} → {row.scope}"
                snapshot.update(fingerprint(store, app, row.scope or "", version))

            snapshot["dry_run"] = dry_run
            snapshot["deployments"] = [
                {"id": d.id, "target": d.target}
                for d in store.deployments_of_job(job_id)
            ]
            opening = row.opened_at is None
            row.opened_at = now()
            store.update_snapshot(row, snapshot)
            db.expunge(row)

        if opening:
            self.notices.emit(row.id, REQUESTED)

        return row

    def fail(self, job_id: str | None, reason: str) -> None:
        """The deploy job stopped before it waited: its request is cancelled."""
        with self.database.session() as db:
            store = RequestStore(db)
            row = store.for_job(job_id)

            if row is None or row.status != PENDING:
                return

            store.settle(row, "cancelled", reason)
            request_id = row.id

        self.notices.emit(request_id, CANCELLED)

    def for_deployment(self, deployment_job_id: str | None) -> str | None:
        with self.database.session() as db:
            row = RequestStore(db).for_job(deployment_job_id)

            return row.id if row is not None else None

    def get(self, request_id: str) -> ApprovalRequest:
        self.settle(request_id)

        with self.database.session() as db:
            row = RequestStore(db).get(request_id)

            if row is None:
                raise NotFound("approval request not found")

            db.expunge(row)

            return row

    def listed(
        self,
        organization_id: str,
        user_id: str,
        statuses: tuple[str, ...] | None,
        project_ids: list[str],
        kind: str | None = None,
        unbound: bool = False,
    ) -> list[ApprovalRequest]:
        """The requests the caller may decide or made, on the projects they reach (and on no project with `unbound`); pending ones past their time or whose shown state changed are settled first."""
        with self.database.session() as db:
            pending = [
                r.id
                for r in RequestStore(db).of_organization(
                    organization_id, (PENDING,), project_ids, kind, unbound=unbound
                )
            ]

        for id in pending:
            self.settle(id)

        with self.database.session() as db:
            rows = [
                r
                for r in RequestStore(db).of_organization(
                    organization_id, statuses, project_ids, kind, unbound=unbound
                )
                if r.requested_by == user_id or user_id in self.approver_ids(r)
            ]
            db.expunge_all()

            return rows

    def counts(
        self,
        organization_id: str,
        user_id: str,
        project_ids: list[str],
        unbound: bool = False,
        app_id: str | None = None,
    ) -> dict[str, int]:
        """How many requests the caller made or may decide are pending, in the history, and waiting for the caller's decision — read as they are stored, without building each request; one past its time counts in the history."""
        with self.database.session() as db:
            store = RequestStore(db)
            rows = [
                r
                for r in store.of_organization(
                    organization_id, None, project_ids, unbound=unbound
                )
                if (r.requested_by == user_id or user_id in self.approver_ids(r))
                and not (app_id and r.app_id != app_id)
            ]
            moment = now()
            pending = [r for r in rows if r.status == PENDING and r.expires_at > moment]
            decided = store.decisions_of([r.id for r in pending])

            return {
                "pending": len(pending),
                "history": len(rows) - len(pending),
                "to_decide": sum(
                    1
                    for r in pending
                    if (r.kind in DEPLOYS or r.opened_at is not None)
                    and self.may(r, user_id)[0]
                    and all(d.user_id != user_id for d in decided.get(r.id, []))
                ),
            }

    @staticmethod
    def approver_ids(row: ApprovalRequest) -> list[str]:
        return [str(a.get("user_id")) for a in loads(row.approvers, [])]

    @staticmethod
    def no_self(row: ApprovalRequest) -> bool:
        return bool(loads(row.policy, {}).get("no_self_approval", True))

    def may(self, row: ApprovalRequest, user_id: str) -> tuple[bool, str]:
        if row.status != PENDING:
            return False, f"the request is {row.status}"

        return may_decide(
            user_id, row.requested_by, self.approver_ids(row), self.no_self(row)
        )

    def settle(self, request_id: str) -> str | None:
        """Expire a pending request past its time, or cancel one whose release, branch or readiness changed; its deployments stop. The new status, None when it still waits."""
        with self.database.session() as db:
            store = RequestStore(db)
            row = store.lock(request_id)

            if row is None or row.status != PENDING:
                return None

            status, reason = self._stale(store, row)

            if status is None:
                return None

            store.settle(row, status, reason)
            job_id = row.job_id
            kind = row.kind

        if kind in DEPLOYS:
            self._stop(job_id, f"approval {status}: {reason}")

        self.notices.emit(request_id, CANCELLED)

        return status

    def remind(self, request_id: str) -> bool:
        """Queue the reminder of an open request within two hours of expiring, once."""
        with self.database.session() as db:
            row = RequestStore(db).lock(request_id)

            if (
                row is None
                or row.status != PENDING
                or row.opened_at is None
                or row.reminded_at is not None
                or row.expires_at - now() > REMIND_BEFORE
            ):
                return False

            row.reminded_at = now()

        self.notices.emit(request_id, EXPIRING)

        return True

    def _stale(
        self, store: RequestStore, row: ApprovalRequest
    ) -> tuple[str | None, str | None]:
        if now() >= row.expires_at:
            return "expired", "nobody decided before it expired"

        if row.kind not in DEPLOYS:
            reason = moved(store, row) if row.opened_at is not None else None

            return ("cancelled", f"{reason}; ask again") if reason else (None, None)

        app = store.app(row.app_id)

        if app is None:
            return "cancelled", "the app is gone"

        before = loads(row.snapshot, {})
        after = fingerprint(store, app, row.scope or "", row.version)
        reason = changed(before, after, row.scope or "")

        if reason is not None:
            return "cancelled", f"{reason}; ask again"

        frozen = self._frozen(store, app, row)

        if frozen is not None:
            return "cancelled", frozen

        if (before.get("readiness") or {}).get("verdict") == "pending" and after[
            "readiness"
        ]["verdict"] != "pending":
            store.update_snapshot(row, {**before, "readiness": after["readiness"]})

        return None, None

    @staticmethod
    def _frozen(store: RequestStore, app: App, row: ApprovalRequest) -> str | None:
        """Why a deploy request can no longer ship: a freeze holds its scope now and the release is no hotfix; None otherwise."""
        freezes = FreezesService(store.db)

        if not row.criticality or freezes.is_hotfix(app, row.version):
            return None

        hold = freezes.hold(app, row.organization_id, row.criticality)

        if hold is None:
            return None

        check = hold.check(row.scope or "")

        return f"{check.id}: {check.detail}; only a hotfix release ships during a freeze, ask again once it lifts"

    def decide(
        self,
        request_id: str,
        user_id: str,
        name: str | None,
        decision: str,
        note: str | None,
        via: str | None,
    ) -> ApprovalRequest:
        """Record `decision` (approve or reject) by `user_id`: a rejection ends the request, the last approval it needs approves it, and its deployments go on or stop."""
        self.settle(request_id)

        with self.database.session() as db:
            store = RequestStore(db)
            row = store.lock(request_id)

            if row is None:
                raise NotFound("approval request not found")

            if row.status != PENDING:
                raise Conflict(
                    f"the request is {row.status}"
                    + (f": {row.reason}" if row.reason else "")
                )

            ok, why = self.may(row, user_id)

            if not ok:
                raise Forbidden(why)

            if row.kind not in DEPLOYS and row.opened_at is None:
                raise Conflict("the request opens once its dry run is shown")

            if any(d.user_id == user_id for d in store.decisions(row.id)):
                raise Conflict("you already decided this request")

            text = (note or "").strip()[:MAX_NOTE] or None
            store.decide(row.id, user_id, name, decision, text, via)
            approvals = sum(
                1 for d in store.decisions(row.id) if d.decision == "approved"
            )
            outcome: str | None = None

            if decision == "rejected":
                outcome = "rejected"
                store.settle(row, "rejected", text)
            elif approvals >= row.required:
                outcome = "approved"
                store.settle(row, "approved")

            job_id = row.job_id
            kind = row.kind

        if outcome is not None:
            self.notices.emit(request_id, DECIDED)

        if outcome == "approved" and kind not in DEPLOYS:
            self._run(request_id)
        elif outcome == "approved":
            with self.database.session() as db:
                ids = [d.id for d in RequestStore(db).deployments_of_job(job_id)]

            Rollout(self.database, self.queue).approved(ids, name, text)
        elif outcome == "rejected" and kind in DEPLOYS:
            self._stop(
                job_id, "approval rejected" + (f": {text}" if text else ""), name
            )

        return self.get(request_id)

    def _run(self, request_id: str) -> None:
        """Queue the job an approved request holds, exactly as it was shown, with dry_run false."""
        with self.database.session() as db:
            row = RequestStore(db).lock(request_id)

            if row is None:
                return

            run = loads(row.body, {})
            job = self.queue.enqueue(
                run["kind"],
                {**run["payload"], "approval": row.id, "approved": True},
                organization_id=row.organization_id,
                app_id=row.app_id,
            )
            row.job_id = job.id

    def cancel(self, request_id: str, reason: str, actor: str | None = None) -> None:
        with self.database.session() as db:
            store = RequestStore(db)
            row = store.lock(request_id)

            if row is None or row.status != PENDING:
                return

            store.settle(row, "cancelled", reason)
            job_id = row.job_id

        self._stop(job_id, f"approval cancelled: {reason}", actor)
        self.notices.emit(request_id, CANCELLED)

    def _stop(self, job_id: str | None, reason: str, actor: str | None = None) -> None:
        with self.database.session() as db:
            ids = [d.id for d in RequestStore(db).deployments_of_job(job_id)]

        Rollout(self.database, self.queue).refused(ids, reason, actor)

    def view(self, row: ApprovalRequest, user_id: str | None = None) -> dict[str, Any]:
        with self.database.session() as db:
            return {
                **self._view(db, row, user_id),
                "events": [
                    timeline(e.kind, e.at, loads(e.payload, {}))
                    for e in RequestStore(db).events(row.id)
                ],
            }

    def views(
        self, rows: list[ApprovalRequest], user_id: str | None = None
    ) -> list[dict[str, Any]]:
        with self.database.session() as db:
            decisions = RequestStore(db).decisions_of([r.id for r in rows])

            return [self._view(db, r, user_id, decisions.get(r.id, [])) for r in rows]

    def _view(
        self,
        db: DbSession,
        row: ApprovalRequest,
        user_id: str | None,
        decided: list[Any] | None = None,
    ) -> dict[str, Any]:
        store = RequestStore(db)
        decisions = decided if decided is not None else store.decisions(row.id)
        by_user = {d.user_id: d.decision for d in decisions}
        project = store.project(row.project_id)
        app = store.app(row.app_id)
        requester = store.user(row.requested_by)
        team = self._team(db, project, loads(row.policy, {}).get("team_id"))
        approvers = loads(row.approvers, [])
        policy = loads(row.policy, {})
        ids = [str(a.get("user_id")) for a in approvers]
        can, why = self.may(row, user_id) if user_id else (False, "sign in to decide")

        if can and user_id in by_user:
            can, why = False, "you already decided this request"

        return {
            "id": row.id,
            "kind": row.kind,
            "action": row.action,
            "title": row.title,
            "status": row.status,
            "project": (
                {"id": project.id, "name": project.name}
                if project is not None
                else None
            ),
            "team": team,
            "app": {"id": app.id, "name": app.name} if app is not None else None,
            "scope": row.scope,
            "criticality": row.criticality,
            "version": row.version,
            "job_id": row.job_id,
            "requested_by": (
                {
                    "user_id": requester.id,
                    "name": people.label(requester) or requester.id,
                }
                if requester is not None
                else None
            ),
            "requested_via": row.requested_via,
            "agent": row.agent,
            "created_at": row.created_at,
            "opened_at": row.opened_at,
            "expires_at": row.expires_at,
            "decided_at": row.decided_at,
            "emailed_at": row.emailed_at,
            "reason": row.reason,
            "required": row.required,
            "approvals": sum(1 for d in decisions if d.decision == "approved"),
            "escalated": bool(policy.get("escalated"))
            or any(ESCALATION in (a.get("rules") or []) for a in approvers),
            "approvers": [
                {
                    "user_id": str(a.get("user_id")),
                    "name": str(a.get("name") or ""),
                    "rules": list(a.get("rules") or []),
                    "decision": by_user.get(str(a.get("user_id"))),
                    "eligible": str(a.get("user_id"))
                    in eligible(row.requested_by, ids, self.no_self(row)),
                }
                for a in approvers
            ],
            "decisions": [
                {
                    "user_id": d.user_id,
                    "name": d.name,
                    "decision": d.decision,
                    "note": d.note,
                    "via": d.via,
                    "at": d.at,
                }
                for d in decisions
            ],
            "policy": policy,
            "snapshot": loads(row.snapshot, {}),
            "can_decide": can,
            "why_not": None if can else why,
            "events": None,
        }

    @staticmethod
    def _team(
        db: DbSession, project: Project | None, team_id: str | None
    ) -> dict[str, str] | None:
        found = project.team_id if project is not None else team_id

        if found is None:
            return None

        team = PolicyService(db).people.team(found)

        return {"id": team.id, "name": team.name} if team is not None else None
