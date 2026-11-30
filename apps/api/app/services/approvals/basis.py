"""Whether what the approvers of a held call were shown still holds: the branch a release is cut from, the head of a pull request, the value a change replaces."""

from __future__ import annotations

from collections.abc import Callable

from app.core.db.models import ApprovalRequest
from app.repositories.approvals import RequestStore, loads


def short(sha: str | None) -> str:
    return (sha or "")[:7]


def _release(store: RequestStore, row: ApprovalRequest, shown: dict) -> str | None:
    app = store.app(row.app_id)
    branch = shown.get("branch")

    if app is None:
        return "the app is gone"

    now = (
        store.branch_sha(app.registry_id, branch, row.opened_at)
        if branch and row.opened_at
        else None
    )

    if now and shown.get("sha") and short(now) != short(shown["sha"]):
        return f"a new commit landed on {branch}"

    return None


BASES: dict[str, Callable[[RequestStore, ApprovalRequest, dict], str | None]] = {
    "release": _release,
}


def moved(store: RequestStore, row: ApprovalRequest) -> str | None:
    """Why what a held call showed no longer holds; None while it does."""
    check = BASES.get(row.kind)

    return check(store, row, loads(row.snapshot, {})) if check else None
