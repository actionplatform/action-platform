"""Read-only checks of the repositories of the code host the organization has connected: branch protection and repository settings."""

from __future__ import annotations

from typing import Annotated, Any

from pydantic import Field

from action_platform.mcp.annotations import READ_ONLY, tool
from action_platform.mcp.tools.remote.common import OrgId
from action_platform.providers.access.github.models import BranchProtection, OrgSettings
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
    @tool(mcp, annotations=READ_ONLY)
    def branch_protection(
        repo: Repo = None, organization: OrgId = None, host: Host = None
    ) -> BranchProtection:
        """Protection of each repository's default branch, from the host's branch rules: whether it is protected, required approving reviews, required status checks, whether force pushes are allowed. A host that does not provide it answers with the hosts that do. Needs org.manage."""
        return remote.branch_protection(repo, organization=organization, host=host)

    @tool(mcp, annotations=READ_ONLY)
    def repo_settings(
        repo: Repo = None, organization: OrgId = None, host: Host = None
    ) -> OrgSettings:
        """Settings of each repository: visibility, default branch, archived, delete branch on merge, auto-merge, secret scanning, push protection, Dependabot alerts and security updates. A value is null when the connection cannot see it. A host that does not provide it answers with the hosts that do. Needs org.manage."""
        return remote.repo_settings(repo, organization=organization, host=host)

    @tool(mcp, annotations=READ_ONLY)
    def github_branch_protection(
        repo: Repo = None, organization: OrgId = None
    ) -> BranchProtection:
        """Deprecated: use branch_protection. Protection of each GitHub repository's default branch. Needs org.manage."""
        return remote.github_branch_protection(repo, organization=organization)

    @tool(mcp, annotations=READ_ONLY)
    def github_repo_settings(
        repo: Repo = None, organization: OrgId = None
    ) -> OrgSettings:
        """Deprecated: use repo_settings. Settings of each GitHub repository. Needs org.manage."""
        return remote.github_repo_settings(repo, organization=organization)
