"""Approval requests the caller may decide or made."""

from __future__ import annotations

from action_platform.remote.resources.base import Resource, _as
from action_platform.remote.schemas import ApprovalRequest, Approvals


class ApprovalsAPI(Resource):
    def approvals(
        self,
        status: str | None = None,
        project: str | None = None,
        organization: str | None = None,
    ) -> Approvals:
        return _as(
            Approvals,
            self._call(
                "GET", "approvals", None, organization, status=status, project=project
            ),
        )

    def approval(self, id: str, organization: str | None = None) -> ApprovalRequest:
        return _as(
            ApprovalRequest, self._call("GET", f"approvals/{id}", None, organization)
        )

    def approve(
        self, id: str, note: str | None = None, organization: str | None = None
    ) -> ApprovalRequest:
        return _as(
            ApprovalRequest,
            self._call("POST", f"approvals/{id}/approve", {"note": note}, organization),
        )

    def reject(
        self, id: str, note: str | None = None, organization: str | None = None
    ) -> ApprovalRequest:
        return _as(
            ApprovalRequest,
            self._call("POST", f"approvals/{id}/reject", {"note": note}, organization),
        )
