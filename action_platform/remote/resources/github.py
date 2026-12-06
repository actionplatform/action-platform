"""Branch protection and settings of the repositories of the code host an organization has connected."""

from __future__ import annotations

from action_platform.providers.access.github.models import (
    BranchProtection,
    OrgSettings,
    RepoSettingsChange,
    RepoSettingsPlan,
)
from action_platform.remote.resources.base import (
    Resource,
    _as,
    _or_held,
)
from action_platform.remote.schemas.approvals import ApprovalHeld


class GithubAPI(Resource):
    def branch_protection(
        self,
        repo: str | None = None,
        organization: str | None = None,
        host: str | None = None,
    ) -> BranchProtection:
        return _as(
            BranchProtection,
            self._call(
                "GET",
                "access/branch-protection",
                None,
                organization,
                repo=repo,
                host=host,
            ),
        )

    def repo_settings(
        self,
        repo: str | None = None,
        organization: str | None = None,
        host: str | None = None,
    ) -> OrgSettings:
        return _as(
            OrgSettings,
            self._call(
                "GET",
                "access/repo-settings",
                None,
                organization,
                repo=repo,
                host=host,
            ),
        )

    def set_repo_settings(
        self,
        delete_branch_on_merge: bool | None = None,
        allow_auto_merge: bool | None = None,
        repo: str | None = None,
        apply: bool = False,
        organization: str | None = None,
        host: str | None = None,
    ) -> RepoSettingsPlan | ApprovalHeld:
        body = {
            "delete_branch_on_merge": delete_branch_on_merge,
            "allow_auto_merge": allow_auto_merge,
            "repo": repo,
            "host": host,
            "apply": apply,
        }

        return _or_held(
            RepoSettingsPlan,
            self._call("PUT", "access/repo-settings", body, organization),
        )

    def repo_settings_default(
        self, organization: str | None = None
    ) -> RepoSettingsChange:
        return _as(
            RepoSettingsChange,
            self._call("GET", "access/repo-settings/default", None, organization),
        )

    def set_repo_settings_default(
        self,
        delete_branch_on_merge: bool | None = None,
        allow_auto_merge: bool | None = None,
        organization: str | None = None,
    ) -> RepoSettingsChange:
        body = {
            "delete_branch_on_merge": delete_branch_on_merge,
            "allow_auto_merge": allow_auto_merge,
        }

        return _as(
            RepoSettingsChange,
            self._call("PUT", "access/repo-settings/default", body, organization),
        )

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
