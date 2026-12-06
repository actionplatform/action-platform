"""What the read tools answer."""

from __future__ import annotations

from pydantic import BaseModel, Field


class RepoProtection(BaseModel):
    repo: str
    default_branch: str
    archived: bool
    protected: bool | None = Field(
        None,
        description="A branch protection rule or an active ruleset applies to the default branch; null when GitHub would not say",
    )
    rule_types: list[str] = Field(
        default_factory=list,
        description="Rule types of the rulesets that apply to the default branch",
    )
    required_reviews: int | None = Field(
        None, description="Approving reviews a pull request needs; 0 when none"
    )
    required_status_checks: list[str] = Field(default_factory=list)
    force_pushes_allowed: bool | None = None
    note: str = Field("", description="Why the protection could not be read")


class BranchProtection(BaseModel):
    org: str
    repos: list[RepoProtection]


class RepoSettings(BaseModel):
    repo: str
    visibility: str
    default_branch: str
    archived: bool
    delete_branch_on_merge: bool | None = None
    allow_auto_merge: bool | None = None
    secret_scanning: str | None = Field(
        None, description="enabled or disabled; null when the token cannot see it"
    )
    secret_scanning_push_protection: str | None = None
    dependabot_alerts: bool | None = Field(
        None, description="null when the token cannot see it"
    )
    dependabot_security_updates: str | None = None


class OrgSettings(BaseModel):
    org: str
    repos: list[RepoSettings]


class RepoSettingsChange(BaseModel):
    """The repository settings a change sets; a field left out is not touched."""

    delete_branch_on_merge: bool | None = None
    allow_auto_merge: bool | None = None

    def fields(self) -> dict[str, bool]:
        return {k: v for k, v in self.model_dump().items() if v is not None}


class RepoSettingsDiff(BaseModel):
    repo: str
    before: dict[str, bool | None]
    after: dict[str, bool]


class RepoSettingsPlan(BaseModel):
    org: str
    host: str = "github"
    apply: bool = False
    applied: bool = False
    held: bool = False
    repos: list[RepoSettingsDiff] = Field(
        default_factory=list,
        description="Each repository the change would modify, with the values it has now and the ones it would get; repositories that already match are left out",
    )
    skipped: dict[str, str] = Field(
        default_factory=dict,
        description="Repositories the change leaves alone, with why (archived)",
    )
    errors: dict[str, str] = Field(
        default_factory=dict,
        description="Repositories the host refused, with its answer; a rule of the repository can refuse a setting",
    )
