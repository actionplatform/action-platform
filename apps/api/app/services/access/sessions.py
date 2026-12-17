"""The agent session a git-flow call names with `session_id`: checked before the call runs, recorded as one of its events once the call succeeds or queues its job."""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from typing import Any

from action_platform.core.access import can
from app.core.db import DbSession
from app.core.errors import Forbidden
from app.modules.agents import CLOSED, SessionsService
from app.services.access.caller import Caller
from app.services.access.job_dispatcher import dry_run
from app.services.access.target import Target

log = logging.getLogger(__name__)

FIELD = "session_id"
MANAGE = "project.manage"
KEPT = ("kind", "code", "branch", "message", "title", "number")
KINDS = (
    (re.compile(r"^apps/[^/]+/branches$"), "branch_created"),
    (re.compile(r"^apps/[^/]+/commit$"), "commit"),
    (re.compile(r"^apps/[^/]+/push$"), "push"),
    (re.compile(r"^apps/[^/]+/pull-request$"), "pull_request_opened"),
    (re.compile(r"^apps/[^/]+/merge$"), "pull_request_merged"),
    (re.compile(r"^apps/[^/]+/issues$"), "issue_created"),
)


@dataclass(frozen=True)
class Attached:
    """The open session a call names, the event kind the call becomes, who made it and what it sent."""

    session_id: str
    app_id: str
    kind: str
    actor_id: str
    body: dict[str, Any] = field(default_factory=dict)


def _own_open_session(db: DbSession, app_id: str, user_id: str) -> str | None:
    """The id of the caller's newest open session on the app; None when there is none or the lookup fails, so the call itself never does."""
    try:
        return SessionsService(db).current(app_id, user_id)
    except Exception:
        log.warning("agent session lookup failed", exc_info=True)

        return None


def kind_of(method: str, path: str) -> str | None:
    if method != "POST":
        return None

    return next((kind for rule, kind in KINDS if rule.match(path)), None)


def attach(
    db: DbSession,
    caller: Caller,
    target: Target,
    method: str,
    path: str,
    parsed: dict | None,
) -> Attached | None:
    """The session `parsed` names, taken out of the body, or the caller's newest open session on the app when it names none; None when there is none or the call is not a git-flow action. An empty `session_id` opts out. 404 for a session of another app, 409 for a closed one, 403 for someone else's session without the maintainer role."""
    if parsed is None:
        return None

    named = FIELD in parsed
    wanted = parsed.pop(FIELD, None)
    kind = kind_of(method, path)

    if kind is None or target.app is None or (named and not wanted):
        return None

    if kind == "pull_request_merged" and dry_run(parsed):
        return None

    if not named:
        found = _own_open_session(db, target.app.id, caller.user.id)

        if found is None:
            return None

        kept = {k: parsed[k] for k in KEPT if k in parsed}

        return Attached(found, target.app.id, kind, caller.user.id, kept)

    row = SessionsService(db).attachable(target.app.id, str(wanted))

    if row.actor_id != caller.user.id and not (
        target.project is not None and can(caller.project_role(target.project), MANAGE)
    ):
        raise Forbidden(
            "only the person who opened the session, or a maintainer, acts in it"
        )

    kept = {k: parsed[k] for k in KEPT if k in parsed}

    return Attached(row.id, target.app.id, kind, caller.user.id, kept)


def _first_line(value: Any) -> str:
    return str(value or "").strip().splitlines()[0] if str(value or "").strip() else ""


def _numbered(noun: str, answer: dict[str, Any], body: dict[str, Any]) -> str:
    number = answer.get("number") or body.get("number")
    title = answer.get("title") or body.get("title") or ""
    parts = [noun, f"#{number}" if number else "", str(title)]

    return " ".join(p for p in parts if p)


def describe(attached: Attached, answer: dict[str, Any]) -> tuple[str, str | None]:
    """The event's title and detail for a call and its answer."""
    body = attached.body
    kind = attached.kind

    if kind == "branch_created":
        return f"started {answer.get('branch') or body.get('kind') or 'a branch'}", None

    if kind == "commit":
        return f"committed {_first_line(body.get('message')) or 'changes'}", answer.get(
            "sha"
        )

    if kind == "push":
        return f"pushed {body.get('branch') or 'a branch'}", None

    if kind == "pull_request_opened":
        return _numbered("opened pull request", answer, body), None

    if kind == "pull_request_merged":
        return _numbered("merged pull request", {}, body), None

    return _numbered("opened issue", answer, body), None


def record(
    db: DbSession,
    attached: Attached,
    answer: dict[str, Any] | None = None,
    status: str = "done",
    detail: str | None = None,
) -> None:
    """Attach the call to its session; a session closed meanwhile keeps its timeline as it was."""
    found = answer or {}
    title, extra = describe(attached, found)
    service = SessionsService(db)
    row = service.get(attached.app_id, attached.session_id)

    if row.status in CLOSED:
        return

    service.record(
        row,
        attached.kind,
        title,
        attached.actor_id,
        status,
        detail or extra,
        found.get("url") if isinstance(found.get("url"), str) else None,
    )
