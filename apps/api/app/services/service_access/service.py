"""The organization as the access engine sees it — members with role and teams from the database, the mapping kept in the plugin options table under `access` — GitHub's provider from the organization's GitHub connection, which wins over any plugin's, and the providers of every bundled plugin the organization's options configure."""

from __future__ import annotations

from typing import Any

from action_platform.core.access import ADMIN_ROLES, highest_team_role
from action_platform.core.exception import ActionPlatformError
from action_platform.core.service_access import (
    Access,
    Audit,
    Directory,
    Mapping,
    Person,
    Plan,
    Who,
)
from action_platform.plugins import registry
from action_platform.providers.access.github import (
    BranchProtection,
    OrgSettings,
    RepoSettingsChange,
    RepoSettingsPlan,
)
from app.core.auth.crypto import Sealer
from app.core.db.database import Database
from app.core.errors import Forbidden, Invalid
from app.repositories.organization import OrganizationRepository
from app.services.integrations.plugins.options import DbOptions
from app.services.organization import OrganizationDirectory as Members
from app.services.service_access.defaults import RepoDefaults
from app.services.service_access.github import KIND as GITHUB, GitHubConnection
from app.services.service_access.hosts import ChecksRepositories, checks_for

MAPPING = ("access", "mapping")


class OrganizationDirectory(Directory):
    def __init__(
        self,
        repo: OrganizationRepository,
        store: DbOptions,
        organization_id: str,
        caller_id: str,
    ) -> None:
        self.repo = repo
        self.store = store
        self.organization_id = organization_id
        self.caller_id = caller_id

    def people(self) -> list[Person]:
        """Each member with the role the mapping's `role:` entries match — owner or admin, else their highest team role — and their team slugs."""
        teams: dict[str, list[str]] = {}
        held: dict[str, list[str]] = {}

        for team in self.repo.teams_of(self.organization_id):
            for user, role in self.repo.team_roster(team.id):
                teams.setdefault(user.id, []).append(team.slug)
                held.setdefault(user.id, []).append(role)

        return [
            Person(
                email=(user.email or "").lower(),
                user_id=user.id,
                name=user.name or "",
                role=member.role
                if member.role in ADMIN_ROLES
                else highest_team_role(held.get(user.id, [])) or member.role,
                teams=tuple(sorted(teams.get(user.id, []))),
            )
            for member, user in self.repo.members_of(self.organization_id)
        ]

    def load(self) -> Mapping:
        return Mapping.of(self.store.get(MAPPING[1]))

    def save(self, mapping: Mapping) -> None:
        self.store.set(MAPPING[1], mapping.as_dict())

    def check_remove(self, person: Person) -> None:
        if self.repo.role_in(person.user_id, self.organization_id) != "owner":
            return

        if self.repo.role_in(self.caller_id, self.organization_id) != "owner":
            raise Forbidden("only an owner may remove an owner")

        owners = [
            m
            for m, _ in self.repo.members_of(self.organization_id)
            if m.role == "owner"
        ]

        if len(owners) <= 1:
            raise Invalid("the organization needs at least one owner")

    def remove(self, person: Person) -> None:
        self.check_remove(person)
        Members(self.repo.db).remove(
            self.organization_id, person.user_id, self.caller_id
        )


class ServiceAccess:
    def __init__(
        self,
        database: Database,
        sealer: Sealer | None,
        repo: OrganizationRepository,
        organization_id: str,
        caller_id: str,
    ) -> None:
        self.database = database
        self.sealer = sealer
        self.repo = repo
        self.organization_id = organization_id
        self.caller_id = caller_id

    def engine(self) -> Access:
        providers, errors = registry.installed().access_providers(self._options)
        providers.pop(GITHUB, None)
        errors.pop(GITHUB, None)

        try:
            github = GitHubConnection(
                self.database, self.sealer, self.organization_id
            ).provider()
        except ActionPlatformError as e:
            errors[GITHUB] = str(e)
        else:
            if github is not None:
                providers[GITHUB] = github

        if not providers and not errors:
            raise Invalid(
                "no service to manage: connect GitHub under Settings → Git, or configure a plugin that brings access under Plugins"
            )

        directory = OrganizationDirectory(
            self.repo,
            self._options(MAPPING[0]),
            self.organization_id,
            self.caller_id,
        )

        return Access(directory, providers, errors)

    def audit(self, service: str | None = None) -> Audit:
        return self.engine().audit(service)

    def who(self, person: str | None = None, service: str | None = None) -> Who:
        return self.engine().who(person, service)

    def sync(self, body: Any) -> Plan:
        return self.engine().sync(body.service, body.apply, body.reimport, body.links)

    def grant(self, body: Any) -> Plan:
        return self.engine().grant(
            body.person,
            body.service,
            body.resource,
            body.level,
            body.account,
            body.apply,
        )

    def revoke(self, body: Any) -> Plan:
        return self.engine().revoke(
            body.person, body.service, body.resource, body.apply
        )

    def offboard(self, body: Any) -> Plan:
        return self.engine().offboard(
            body.person, body.apply, body.remove_from_platform
        )

    def branch_protection(
        self, repo: str | None = None, host: str | None = None
    ) -> BranchProtection:
        return self._checks(host).branch_protection(repo)

    def repo_settings(
        self, repo: str | None = None, host: str | None = None
    ) -> OrgSettings:
        return self._checks(host).repo_settings(repo)

    def plan_repo_settings(
        self,
        change: RepoSettingsChange,
        repo: str | None = None,
        host: str | None = None,
    ) -> RepoSettingsPlan:
        plan = self._checks(host).plan_repo_settings(change, repo)
        plan.host = host or GITHUB

        return plan

    def set_repo_settings(
        self,
        change: RepoSettingsChange,
        repo: str | None = None,
        host: str | None = None,
    ) -> RepoSettingsPlan:
        plan = self._checks(host).set_repo_settings(change, repo)
        plan.host = host or GITHUB

        return plan

    def repo_default(self) -> RepoSettingsChange:
        return RepoDefaults(self.database, self.sealer, self.organization_id).get()

    def set_repo_default(self, change: RepoSettingsChange) -> RepoSettingsChange:
        return RepoDefaults(self.database, self.sealer, self.organization_id).set(
            change, self.caller_id
        )

    def github_branch_protection(self, repo: str | None = None) -> BranchProtection:
        return self.branch_protection(repo, GITHUB)

    def github_repo_settings(self, repo: str | None = None) -> OrgSettings:
        return self.repo_settings(repo, GITHUB)

    def _checks(self, host: str | None) -> ChecksRepositories:
        return checks_for(self.database, self.sealer, self.organization_id, host)

    def _options(self, slug: str) -> DbOptions:
        return DbOptions(self.database, slug, self.organization_id, self.sealer)
