"""Access on the organization's services: the request bodies; the answers are the library's models."""

from pydantic import BaseModel, Field

from action_platform.core.service_access.models import Audit, Plan, Who
from action_platform.providers.access.github import (
    BranchProtection,
    OrgSettings,
    RepoSettingsChange,
    RepoSettingsPlan,
)

__all__ = [
    "Audit",
    "AuditPage",
    "BranchProtection",
    "GrantRequest",
    "OffboardRequest",
    "OrgSettings",
    "PersonGrant",
    "Plan",
    "RepoSettingsChange",
    "RepoSettingsPlan",
    "RepoSettingsRequest",
    "RevokeRequest",
    "SyncRequest",
    "Who",
]


class AuditPage(Audit):
    total: int
    page: int
    per: int


class SyncRequest(BaseModel):
    service: str | None = None
    apply: bool = False
    reimport: bool = False
    links: dict[str, dict[str, str]] | None = Field(
        None,
        description="{member email: {service: account}} for accounts that are not the member's email",
    )


class GrantRequest(BaseModel):
    person: str
    service: str
    resource: str
    level: str
    account: str | None = None
    apply: bool = False


class PersonGrant(BaseModel):
    service: str
    resource: str
    level: str
    account: str | None = None
    apply: bool = False


class RevokeRequest(BaseModel):
    person: str
    service: str
    resource: str
    apply: bool = False


class OffboardRequest(BaseModel):
    person: str
    apply: bool = False
    remove_from_platform: bool = False


class RepoSettingsRequest(RepoSettingsChange):
    repo: str | None = Field(
        None, description="Only this repository; every repository if empty"
    )
    host: str | None = Field(
        None,
        description="Code host kind; the organization's connected host if empty",
    )
    apply: bool = Field(
        False, description="false only shows what would change (a dry run)"
    )
