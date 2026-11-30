"""What an approval request tells people: its events (`approval.requested`, `approval.decided`, `approval.expiring`, `approval.cancelled`, `approval.executed`), kept on the request, and the e-mails the worker sends for them. Every e-mail only links to the request; nothing is decided from it."""

from __future__ import annotations

import os
from collections.abc import Mapping
from datetime import timedelta
from typing import Any

from action_platform.core.exception import ProviderError
from action_platform.runtime.settings import settings
from app.core.db import DbSession
from app.core.db.database import Database
from app.core.db.models import User
from app.core.shared import people
from app.core.shared.clock import now
from app.core.shared.email_layout import Action, Content, Strong, origin, render
from app.core.shared.mail import Mail, Mailer, mailer_from_env
from app.modules.governance.kinds import ApprovalJob
from app.modules.governance.models import ApprovalEvent, ApprovalRequest
from app.modules.governance.repositories.approvals import RequestStore, loads
from app.modules.governance.services.approvals.catalog import BY_ID
from app.modules.governance.services.approvals.resolver import eligible
from app.services.jobs.queue import SCHEDULED

REQUESTED = "approval.requested"
DECIDED = "approval.decided"
EXPIRING = "approval.expiring"
CANCELLED = "approval.cancelled"
EXECUTED = "approval.executed"
EVENTS = (REQUESTED, DECIDED, EXPIRING, CANCELLED, EXECUTED)
REMIND_BEFORE = timedelta(hours=2)


def link(public_url: str, request_id: str) -> str:
    return f"{public_url.rstrip('/')}/approvals/{request_id}"


def envelope(
    store: RequestStore, row: ApprovalRequest, kind: str, public_url: str
) -> dict[str, Any]:
    """The event as a plugin or a webhook would read it: what the request is, who asked, who approves, where it stands."""
    organization = store.organization(row.organization_id)
    project = store.project(row.project_id)
    app = store.app(row.app_id)
    requester = store.user(row.requested_by)
    decisions = store.decisions(row.id)

    return {
        "kind": kind,
        "at": now().isoformat() + "Z",
        "organization": {
            "id": row.organization_id,
            "slug": organization.slug if organization else None,
        },
        "project": {
            "id": row.project_id,
            "name": project.name if project else None,
            "slug": project.slug if project else None,
        },
        "app": {"id": app.id, "name": app.name} if app is not None else None,
        "request": {
            "id": row.id,
            "kind": row.kind,
            "action": row.action,
            "title": row.title,
            "status": row.status,
            "scope": row.scope,
            "criticality": row.criticality,
            "version": row.version,
            "required": row.required,
            "approvals": sum(1 for d in decisions if d.decision == "approved"),
            "expires_at": row.expires_at.isoformat() + "Z",
            "reason": row.reason,
            "url": link(public_url, row.id),
        },
        "requested_by": {
            "user_id": row.requested_by,
            "name": people.label(requester),
            "agent": row.agent,
            "via": row.requested_via,
        },
        "approvers": [
            {"user_id": a.get("user_id"), "name": a.get("name")}
            for a in loads(row.approvers, [])
        ],
        "decisions": [
            {
                "user_id": d.user_id,
                "name": d.name,
                "decision": d.decision,
                "note": d.note,
            }
            for d in decisions
        ],
    }


def published(database: Database, event_id: str) -> tuple[str, dict[str, Any]] | None:
    """The organization of an event and its envelope as plugins receive it, with the event's id; None once the event is gone."""
    with database.session() as db:
        event = RequestStore(db).get_event(event_id)

        if event is None:
            return None

        return event.organization_id, {**loads(event.payload, {}), "id": event.id}


class ApprovalNotices:
    """Records an event on its request and queues the e-mails it sends."""

    def __init__(
        self, database: Database, queue: Any, public_url: str | None = None
    ) -> None:
        self.database = database
        self.queue = queue
        self.public_url = (
            public_url if public_url is not None else settings.api.public_url
        )

    def emit(
        self, request_id: str, kind: str, extra: dict[str, Any] | None = None
    ) -> str | None:
        with self.database.session() as db:
            store = RequestStore(db)
            row = store.get(request_id)

            if row is None:
                return None

            event = store.event(
                row,
                kind,
                {**envelope(store, row, kind, self.public_url), **(extra or {})},
            )
            found, organization_id = event.id, row.organization_id

        self.queue.enqueue(
            ApprovalJob.NOTIFY,
            {"request_id": request_id, "event_id": found},
            organization_id=organization_id,
        )

        return found


class ApprovalMail:
    """The e-mails of one event: approvers when a request opens or is about to expire (when its policy e-mails them), its requester when it is decided, expires or is cancelled. Without SMTP nothing is sent."""

    def __init__(
        self, database: Database, mailer: Mailer | None, public_url: str
    ) -> None:
        self.database = database
        self.mailer = mailer
        self.public_url = public_url

    @classmethod
    def from_env(
        cls, database: Database, public_url: str, env: Mapping[str, Any] | None = None
    ) -> ApprovalMail:
        return cls(
            database,
            mailer_from_env(env if env is not None else os.environ),
            public_url,
        )

    def send(self, request_id: str, event_id: str) -> dict[str, Any]:
        with self.database.session() as db:
            store = RequestStore(db)
            row = store.get(request_id)
            event = store.get_event(event_id)

            if row is None or event is None:
                return {"sent": 0, "skipped": "the request is gone"}

            mails = self._mails(db, store, row, event)

        if self.mailer is None:
            return {"sent": 0, "skipped": "no SMTP configured"}

        sent, failed = 0, []

        for mail in mails:
            try:
                self.mailer.send(mail)
                sent += 1
            except ProviderError as e:
                failed.append(str(e))

        if sent and event.kind == REQUESTED:
            with self.database.session() as db:
                found = RequestStore(db).get(request_id)

                if found is not None:
                    found.emailed_at = now()

        return {"sent": sent, "failed": failed}

    def _mails(
        self,
        db: DbSession,
        store: RequestStore,
        row: ApprovalRequest,
        event: ApprovalEvent,
    ) -> list[Mail]:
        if event.kind == EXECUTED:
            return []

        policy = loads(row.policy, {})
        approvers = [str(a.get("user_id")) for a in loads(row.approvers, [])]
        ids = eligible(
            row.requested_by, approvers, bool(policy.get("no_self_approval", True))
        )

        if event.kind in (REQUESTED, EXPIRING):
            if not policy.get("email_approvers", True):
                return []

            decided = {d.user_id for d in store.decisions(row.id)}
            wanted = [i for i in ids if i not in decided]

            return [
                self._ask(store, row, user, event.kind == EXPIRING)
                for user in store.users(wanted)
                if user.email
            ]

        requester = store.user(row.requested_by)

        if requester is None or not requester.email:
            return []

        return [self._outcome(store, row, requester)]

    def _facts(self, store: RequestStore, row: ApprovalRequest) -> list[Any]:
        snapshot = loads(row.snapshot, {})
        project = store.project(row.project_id)
        app = store.app(row.app_id)

        if row.kind not in ("deploy", "rollback"):
            return _held_facts(row, snapshot, project, app)

        readiness = snapshot.get("readiness") or {}
        dry = snapshot.get("dry_run")
        targets = ", ".join(
            d.get("target", "") for d in snapshot.get("deployments") or []
        )
        facts: list[Any] = [
            [
                "Project / app: ",
                Strong(
                    f"{project.name if project else ''} / {app.name if app else ''}"
                ),
            ],
            [
                "Release: ",
                Strong(str(snapshot.get("tag") or row.version or "the head release")),
                f" · live now {snapshot.get('live_version') or 'nothing'}",
            ],
            f"Scope: {row.scope} ({row.criticality})",
            f"Readiness for {row.scope}: {readiness.get('verdict') or 'not checked'}"
            + (
                f" — failing: {', '.join(readiness['failing'])}"
                if readiness.get("failing")
                else ""
            ),
        ]

        if snapshot.get("reason"):
            facts.append(f"Hotfix during a freeze: {snapshot['reason']}")

        if targets:
            facts.append(f"Targets: {targets}")

        if dry is not None:
            facts.append(f"Dry run: {_dry(dry)}")

        return facts

    def _ask(
        self, store: RequestStore, row: ApprovalRequest, user: User, reminder: bool
    ) -> Mail:
        organization = store.organization(row.organization_id)
        org = organization.name if organization else ""
        requester = store.user(row.requested_by)
        who = people.label(requester) or "The platform"
        by = f"An agent session ({row.requested_via}) of {who}" if row.agent else who
        listed = loads(row.approvers, [])
        deciding = eligible(
            row.requested_by,
            [str(a.get("user_id")) for a in listed],
            bool(loads(row.policy, {}).get("no_self_approval", True)),
        )
        approvers = ", ".join(
            str(a.get("name")) for a in listed if str(a.get("user_id")) in deciding
        )
        url = link(self.public_url, row.id)
        action = BY_ID[row.action]
        lead = "Reminder: approval needed" if reminder else "Approval needed"

        if row.kind in ("deploy", "rollback"):
            verb = "roll back to" if row.kind == "rollback" else "deploy"
            preheader = f"{by} asked to {verb} {row.version or 'a release'}; it waits for your approval."
            asked = f"{by} asked to {verb} this release."
        else:
            preheader = f"{by} asked for {row.title}; it waits for your approval."
            asked = f"{by} asked for this {action.label.lower()}."

        text, html = render(
            Content(
                title=f"{row.title}",
                preheader=preheader,
                paragraphs=[
                    f"{asked} It waits for your approval and runs nothing until then.",
                    *self._facts(store, row),
                    f"Expires {row.expires_at:%Y-%m-%d %H:%M} UTC"
                    + (
                        " — about two hours from now."
                        if reminder
                        else f"; you get one reminder {int(REMIND_BEFORE.total_seconds() // 3600)} h before."
                    )
                    + f" Approvals needed: {row.required}. Approvers: {approvers}.",
                    "The button opens the request on the platform: you sign in and approve or reject it there. Nothing is approved from this e-mail.",
                ],
                action=Action("Review the request", url),
                reason=f"You receive this because you approve “{action.label.lower()}” in the {org} organization.",
                instance=origin(url),
            )
        )

        return Mail(
            user.email, f"{lead}: {row.kind.replace('_', ' ')} {row.title}", text, html
        )

    def _outcome(self, store: RequestStore, row: ApprovalRequest, user: User) -> Mail:
        decisions = store.decisions(row.id)
        url = link(self.public_url, row.id)
        last = decisions[-1] if decisions else None
        heading = {
            "approved": "Approved",
            "rejected": "Rejected",
            "expired": "Expired",
            "cancelled": "Cancelled",
        }.get(row.status, row.status.capitalize())
        lines: list[Any] = []

        if row.status in ("approved", "rejected") and last is not None:
            lines.append(
                [Strong(last.name or "An approver"), f" {row.status} it."]
                + ([f" Note: {last.note}"] if last.note else [])
            )

        lines.append(
            {
                "approved": "It runs now, exactly as it was shown.",
                "rejected": "Nothing runs.",
                "expired": "Nobody decided before it expired. Nothing runs; ask again with a new deploy.",
                "cancelled": f"Nothing runs: {row.reason or 'it was cancelled'}.",
            }.get(row.status, "")
        )
        text, html = render(
            Content(
                title=f"{heading}: {row.title}",
                preheader=f"Your request {row.title} was {row.status}.",
                paragraphs=lines,
                action=Action("Open the request", url),
                reason="You receive this because you asked for this approval.",
                instance=origin(url),
            )
        )

        return Mail(
            user.email,
            f"{heading}: {row.kind.replace('_', ' ')} {row.title}",
            text,
            html,
        )


def _dry(found: Any) -> str:
    rows = found if isinstance(found, list) else [found]
    failed = [r for r in rows if isinstance(r, dict) and not r.get("ok", False)]

    if not failed:
        return "ok"

    return "; ".join(str(r.get("error") or "failed") for r in failed)


class ApprovalSweep:
    """Every few minutes: pending requests past their time expire, those whose release, branch or readiness changed are cancelled, the approvers of one about to expire get their reminder, and an approved deploy whose deployments ended outside a step is reported executed."""

    def __init__(self, database: Database, queue: Any, requests: Any) -> None:
        self.database = database
        self.queue = queue
        self.requests = requests

    def schedule(self, after: timedelta = timedelta(minutes=5)) -> None:
        self.queue.enqueue_next(ApprovalJob.SWEEP, after, SCHEDULED)

    def run(self) -> dict[str, int]:
        self.schedule()

        with self.database.session() as db:
            ids = [r.id for r in RequestStore(db).open()]

        settled = reminded = 0

        for id in ids:
            if self.requests.settle(id) is not None:
                settled += 1
            elif self.requests.remind(id):
                reminded += 1

        return {
            "open": len(ids),
            "settled": settled,
            "reminded": reminded,
            "executed": self.requests.unreported(),
        }


def _held_facts(
    row: ApprovalRequest, snapshot: dict[str, Any], project: Any, app: Any
) -> list[Any]:
    """What a held release, merge or change shows its approvers."""
    where = " / ".join(
        n for n in (project.name if project else "", app.name if app else "") if n
    )
    facts: list[Any] = [["Project / app: ", Strong(where)]] if where else []

    if row.kind == "release":
        facts.append(
            [
                "Release: ",
                Strong(
                    f"{snapshot.get('current') or '?'} → {snapshot.get('next') or '?'}"
                ),
                f" from {snapshot.get('branch')} at {str(snapshot.get('sha') or '')[:7]}",
            ]
        )
    elif row.kind == "merge":
        facts.append(
            [
                "Pull request: ",
                Strong(f"#{snapshot.get('number')}"),
                f" {snapshot.get('head')} → {snapshot.get('base')} at {str(snapshot.get('sha') or '')[:7]}",
            ]
        )
    else:
        team = (snapshot.get("team") or {}).get("name")
        member = (snapshot.get("member") or {}).get("name")
        facts.append(
            ["Change: ", Strong(str(snapshot.get("change") or row.action))]
            + ([f" · team {team}"] if team else [])
            + ([f" · member {member}"] if member else [])
        )
        facts.append(
            f"Now: {_value(snapshot.get('before'))} · after: {_value(snapshot.get('after'))}"
        )

    dry = snapshot.get("dry_run")

    if dry is not None:
        facts.append(f"Dry run: {_dry(dry)}")

    return facts


def _value(value: Any) -> str:
    if value is None:
        return "none"

    if isinstance(value, dict):
        return ", ".join(
            f"{k} {v}" for k, v in value.items() if v not in (None, "", [], {})
        )

    return str(value)
