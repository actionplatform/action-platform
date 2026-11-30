"""Whether what the approvers of a held call were shown still holds: the branch a release is cut from, the head of a pull request, the value a change replaces."""

from __future__ import annotations

from collections.abc import Callable

from app.core.db.models import ApprovalRequest
from app.repositories.approvals import RequestStore, loads


def short(sha: str | None) -> str:
    return (sha or "")[:7]


def _tip(store: RequestStore, row: ApprovalRequest, branch: str | None) -> str | None:
    app = store.app(row.app_id)

    if app is None or not branch or row.opened_at is None:
        return None

    return store.branch_sha(app.registry_id, branch, row.opened_at)


def _release(store: RequestStore, row: ApprovalRequest, shown: dict) -> str | None:
    if store.app(row.app_id) is None:
        return "the app is gone"

    now = _tip(store, row, shown.get("branch"))

    if now and shown.get("sha") and short(now) != short(shown["sha"]):
        return f"a new commit landed on {shown['branch']}"

    return None


def _merge(store: RequestStore, row: ApprovalRequest, shown: dict) -> str | None:
    if store.app(row.app_id) is None:
        return "the app is gone"

    now = _tip(store, row, shown.get("head"))

    if now and shown.get("sha") and short(now) != short(shown["sha"]):
        return f"the head of #{shown.get('number')} moved"

    return None


BASES: dict[str, Callable[[RequestStore, ApprovalRequest, dict], str | None]] = {
    "release": _release,
    "merge": _merge,
}


def moved(store: RequestStore, row: ApprovalRequest) -> str | None:
    """Why what a held call showed no longer holds; None while it does."""
    check = BASES.get(row.kind)

    return check(store, row, loads(row.snapshot, {})) if check else None
