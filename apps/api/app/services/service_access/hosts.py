"""Repository checks per code host: the hosts that answer branch protection and repository settings, and the refusal for one that does not."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from action_platform.core.service_access import AccessError
from action_platform.providers.access.github import (
    BranchProtection,
    OrgSettings,
    RepoSettingsChange,
    RepoSettingsPlan,
)
from app.core.auth.crypto import Sealer
from app.core.db.database import Database
from app.services.integrations.hosts.credentials import FreshCredentials
from app.services.service_access.github import KIND as GITHUB, GitHubConnection


@runtime_checkable
class ChecksRepositories(Protocol):
    """A code host connection that reads the protection and the settings of the repositories of the organization it manages."""

    def branch_protection(self, repo: str | None = None) -> BranchProtection:
        """Protection of each repository's default branch."""

    def repo_settings(self, repo: str | None = None) -> OrgSettings:
        """Settings of each repository."""

    def plan_repo_settings(
        self, change: RepoSettingsChange, repo: str | None = None
    ) -> RepoSettingsPlan:
        """What `change` would modify; reads only."""

    def set_repo_settings(
        self, change: RepoSettingsChange, repo: str | None = None
    ) -> RepoSettingsPlan:
        """Write `change`; a repository the host refuses is reported, the others still change."""

    def set_repo_settings_in(
        self, change: RepoSettingsChange, owner: str, repo: str
    ) -> RepoSettingsPlan:
        """Write `change` on `repo` when `owner` is the organization the connection manages; otherwise nothing, and an empty plan."""


CHECKS: dict[str, type[GitHubConnection]] = {GITHUB: GitHubConnection}


def connected_kinds(
    database: Database, sealer: Sealer | None, organization_id: str
) -> list[str]:
    """The kinds of code host the organization has connected, each once, in the order the platform lists them."""
    with database.session() as s:
        hosts = FreshCredentials(s, sealer).hosts_of(organization_id)
        s.commit()

    kinds: list[str] = []

    for host in hosts:
        if host.kind not in kinds:
            kinds.append(host.kind)

    return kinds


def checks_for(
    database: Database,
    sealer: Sealer | None,
    organization_id: str,
    host: str | None = None,
) -> ChecksRepositories:
    """The checks of `host`; without it, of the first connected host that has them, or GitHub when none is connected."""
    if host is None:
        kinds = connected_kinds(database, sealer, organization_id)
        host = next((k for k in kinds if k in CHECKS), kinds[0] if kinds else GITHUB)

    if host not in CHECKS:
        raise AccessError(
            f"{host}: branch protection and repository settings are not available for this host; supported: {', '.join(sorted(CHECKS))}"
        )

    return CHECKS[host](database, sealer, organization_id)
