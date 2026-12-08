"""Read-only checks of the repositories of the code host the organization has connected: branch protection and repository settings."""

from __future__ import annotations

from typing import Annotated, Any

from pydantic import Field

from action_platform.core.operations import operation
from action_platform.mcp import schemas
from action_platform.mcp.annotations import REACHES_OUT, READ_ONLY, legacy_tool, tool
from action_platform.mcp.tools.remote.common import OrgId
from action_platform.providers.access.github.models import (
    BranchProtection,
    OrgSettings,
    RepoSettingsChange,
    RepoSettingsPlan,
)
from action_platform.remote.client import Remote

Repo = Annotated[
    str | None, Field(description="Only this repository; every repository if empty")
]
Host = Annotated[
    str | None,
    Field(
        description="Code host kind (github, gitlab, bitbucket); the organization's connected host if empty"
    ),
]


def register(mcp: Any, remote: Remote) -> None:
    @tool(
        mcp,
        operation("security", "branches"),
        aliases=("branch_protection",),
        annotations=READ_ONLY,
    )
    def branch_protection(
        repo: Repo = None, organization: OrgId = None, host: Host = None
    ) -> BranchProtection:
        """Protection of each repository's default branch, from the host's branch rules: whether it is protected, required approving reviews, required status checks, whether force pushes are allowed. A host that does not provide it answers with the hosts that do. Needs org.manage."""
        return remote.branch_protection(repo, organization=organization, host=host)

    @tool(
        mcp,
        operation("security", "settings"),
        aliases=("repo_settings",),
        annotations=READ_ONLY,
    )
    def repo_settings(
        repo: Repo = None, organization: OrgId = None, host: Host = None
    ) -> OrgSettings:
        """Settings of each repository: visibility, default branch, archived, delete branch on merge, auto-merge, secret scanning, push protection, Dependabot alerts and security updates. A value is null when the connection cannot see it. A host that does not provide it answers with the hosts that do. Needs org.manage."""
        return remote.repo_settings(repo, organization=organization, host=host)

    @tool(
        mcp,
        operation("security", "configure"),
        aliases=("set_repo_settings",),
        annotations=REACHES_OUT,
    )
    def set_repo_settings(
        delete_branch_on_merge: Annotated[
            bool | None,
            Field(description="Delete a pull request's head branch when it merges"),
        ] = None,
        allow_auto_merge: Annotated[
            bool | None, Field(description="Allow auto-merge on pull requests")
        ] = None,
        repo: Repo = None,
        apply: Annotated[
            bool, Field(description="false only shows what would change (dry run)")
        ] = False,
        organization: OrgId = None,
        host: Host = None,
    ) -> RepoSettingsPlan | schemas.ApprovalHeld:
        """Turn repository settings on or off across the organization's repositories (every one, or only `repo`). A dry run until `apply` is true: each repository's value now and after. Held for an approval when the organization's policy holds repository settings changes; a repository whose rules refuse a setting is reported in `errors`. Needs org.manage."""
        return remote.set_repo_settings(
            delete_branch_on_merge,
            allow_auto_merge,
            repo,
            apply,
            organization=organization,
            host=host,
        )

    @tool(
        mcp,
        operation("security", "defaults"),
        aliases=("repo_settings_default",),
        annotations=READ_ONLY,
    )
    def repo_settings_default(organization: OrgId = None) -> RepoSettingsChange:
        """The repository settings the organization writes on a repository when its app is added or imported; a setting that is null is left as the host has it. Needs org.manage."""
        return remote.repo_settings_default(organization=organization)

    @tool(
        mcp,
        operation("security", "standardize"),
        aliases=("set_repo_settings_default",),
        annotations=REACHES_OUT,
    )
    def set_repo_settings_default(
        delete_branch_on_merge: Annotated[
            bool | None,
            Field(description="Delete a pull request's head branch when it merges"),
        ] = None,
        allow_auto_merge: Annotated[
            bool | None, Field(description="Allow auto-merge on pull requests")
        ] = None,
        organization: OrgId = None,
    ) -> RepoSettingsChange:
        """Replace the organization's default repository settings: a setting left out stops being written. It changes no repository that exists (security_configure does); it is written on a repository when its app is added or imported, and recorded in the audit trail. Needs org.manage."""
        return remote.set_repo_settings_default(
            delete_branch_on_merge, allow_auto_merge, organization=organization
        )

    @legacy_tool(
        mcp, "github_branch_protection", "security_branches", annotations=READ_ONLY
    )
    def github_branch_protection(
        repo: Repo = None, organization: OrgId = None
    ) -> BranchProtection:
        """Deprecated: use security_branches. Protection of each GitHub repository's default branch. Needs org.manage."""
        return remote.github_branch_protection(repo, organization=organization)

    @legacy_tool(
        mcp, "github_repo_settings", "security_settings", annotations=READ_ONLY
    )
    def github_repo_settings(
        repo: Repo = None, organization: OrgId = None
    ) -> OrgSettings:
        """Deprecated: use security_settings. Settings of each GitHub repository. Needs org.manage."""
        return remote.github_repo_settings(repo, organization=organization)
