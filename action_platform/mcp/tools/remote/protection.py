"""Git-flow enforced on the code host: what an app's host enforces, rule by rule, and applying the platform's rules."""

from __future__ import annotations

from typing import Annotated, Any

from pydantic import Field

from action_platform.core.operations import operation
from action_platform.mcp import schemas
from action_platform.mcp.annotations import REACHES_OUT, READ_ONLY, tool
from action_platform.mcp.tools.remote.common import AppId, OrgId, app_in_project, org_of
from action_platform.remote.client import Remote


def register(mcp: Any, remote: Remote) -> None:
    @tool(
        mcp,
        operation("branches", "protection"),
        annotations=READ_ONLY,
    )
    def protection_status(
        id: AppId,
        refresh: Annotated[
            bool,
            Field(description="true reads the code host now instead of the last check"),
        ] = False,
    ) -> schemas.Protection:
        """Whether the app's code host enforces git-flow: `enforce` (and whether the app or the organization default decides), and per rule — direct push, force push, deletion, pull request, required checks, branch names, Conventional Commits, release branches (creating, pushing to, force-pushing and deleting release/** reserved for the GitHub App, GitHub only), branch deletion on every branch (inactive with the reason) — `native` (the host refuses it), `check` (a required CI check refuses it) or `inactive` with the reason; `drift` lists what differs from the policy."""
        project, app = app_in_project(remote, id)

        return remote.protection(project.id, app.id, refresh, org_of(project))

    @tool(
        mcp,
        operation("branches", "protect"),
        annotations=REACHES_OUT,
    )
    def apply_protection(
        id: AppId,
        enforce: Annotated[
            bool | None,
            Field(
                description="true turns enforcement on for this app and has the platform apply the rules (kept and reapplied when the host drifts), false off; null leaves the setting and has the platform apply the rules once"
            ),
        ] = None,
    ) -> schemas.Protection | schemas.ApprovalHeld:
        (
            """Apply the git-flow rules to the app's protected branches on the code host (needs app.configure): no direct push, force push or deletion, merges only through a pull request whose checks pass, release/** created, pushed to, force-pushed and deleted only by the platform's GitHub App on GitHub; only the platform's own account may push release commits. Changes who can push to the repository — ask first. When the approval policy holds app settings changes, setting `enforce` changes nothing yet: the answer is `approval` and `message` (waiting for approval: <id>), and it happens once approved (deployments_approvals, deployments_decide)."""
            ""
        )
        project, app = app_in_project(remote, id)
        organization = org_of(project)

        if enforce is not None:
            return remote.set_protection(project.id, app.id, enforce, organization)

        return remote.apply_protection(project.id, app.id, organization)

    @tool(mcp, annotations=READ_ONLY)
    def protection_default(organization: OrgId = None) -> schemas.ProtectionDefault:
        """Whether the organization enforces git-flow on the code host of every app that sets nothing of its own: `enforce` true means an app, new or imported, reports `enforce: true` with `source: organization`. An organization that never set it enforces."""
        return remote.protection_default(organization)

    @tool(mcp, annotations=REACHES_OUT)
    def set_protection_default(
        enforce: Annotated[
            bool,
            Field(
                description="true enforces git-flow on every app that sets nothing of its own and queues a sweep that applies the rules to them; false stops enforcing those apps"
            ),
        ],
        organization: OrgId = None,
    ) -> schemas.ProtectionDefault:
        """Set the organization's default for git-flow enforcement on the code host (needs settings.manage). Turning it on queues the sweep that applies the rules to the apps that follow the default, which changes who can push to their repositories — ask first. An app with its own setting (apply_protection) keeps it."""
        return remote.set_protection_default(enforce, organization)
