"""GitHub settings of an app's repository."""

from __future__ import annotations

from action_platform.providers.access.github.models import BranchProtection, OrgSettings
from action_platform.remote.resources.base import (
    Resource,
    _as,
)


class GithubAPI(Resource):
    def github_branch_protection(
        self, repo: str | None = None, organization: str | None = None
    ) -> BranchProtection:
        return _as(
            BranchProtection,
            self._call(
                "GET", "access/github/branch-protection", None, organization, repo=repo
            ),
        )

    def github_repo_settings(
        self, repo: str | None = None, organization: str | None = None
    ) -> OrgSettings:
        return _as(
            OrgSettings,
            self._call(
                "GET", "access/github/repo-settings", None, organization, repo=repo
            ),
        )
