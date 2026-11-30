"""Governance: approval policies, approval requests and freezes. The rest of the API imports only what this package exports; each name loads its module on first access, so a context governance itself imports can import this package back."""

from __future__ import annotations

from importlib import import_module
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from app.modules.governance.kinds import ApprovalKind
    from app.modules.governance.repositories.approvals import RequestStore, loads
    from app.modules.governance.schemas.freezes import TimezoneSetting
    from app.modules.governance.services.approvals import (
        ApprovalRequests,
        ApprovalSweep,
        Held,
        Requester,
        Requirement,
        approved_run,
    )
    from app.modules.governance.services.freezes import FreezesService

LAZY = {
    "ApprovalKind": "app.modules.governance.kinds",
    "RequestStore": "app.modules.governance.repositories.approvals",
    "loads": "app.modules.governance.repositories.approvals",
    "TimezoneSetting": "app.modules.governance.schemas.freezes",
    "ApprovalRequests": "app.modules.governance.services.approvals",
    "ApprovalSweep": "app.modules.governance.services.approvals",
    "Held": "app.modules.governance.services.approvals",
    "Requester": "app.modules.governance.services.approvals",
    "Requirement": "app.modules.governance.services.approvals",
    "approved_run": "app.modules.governance.services.approvals",
    "FreezesService": "app.modules.governance.services.freezes",
}

__all__ = [
    "ApprovalKind",
    "ApprovalRequests",
    "ApprovalSweep",
    "FreezesService",
    "Held",
    "RequestStore",
    "Requester",
    "Requirement",
    "TimezoneSetting",
    "approved_run",
    "loads",
]


def __getattr__(name: str) -> Any:
    if name not in LAZY:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")

    value = getattr(import_module(LAZY[name]), name)
    globals()[name] = value

    return value
