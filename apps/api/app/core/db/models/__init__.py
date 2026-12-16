"""Every table the API owns, one module per context; `TABLES` is the creation order."""

from app.core.db.models.activity import (
    BackMerge,
    PullRequest,
    Release,
    ReleaseReadiness,
)
from app.core.db.models.ai import AiResult, AiSettings, AiUsage
from app.core.db.models.ai_fix import AiFixRun
from app.core.db.models.auth import Account, DeviceCode, Session, User, Verification
from app.core.db.models.base import KEY, SHORT, Base, now
from app.core.db.models.ci import CiHost, CiRun
from app.core.db.models.configuration import AppConfig, AppSnapshot, ChangeRun
from app.core.db.models.deployments import (
    AwsLegacyPrefix,
    Deployment,
    DeploymentEvent,
    DeploymentStep,
)
from app.core.db.models.integrations import (
    HostBudget,
    HostResponse,
    OAuthApp,
    PluginCheck,
    PluginOption,
    ServiceConnection,
    SigningKey,
    SourceHost,
    TemplateSource,
)
from app.core.db.models.jobs import Job, JobLog, Worker
from app.core.db.models.organization import (
    ApiToken,
    ApiTokenClient,
    AuditEvent,
    Invitation,
    Member,
    Organization,
    OrganizationSetting,
    OrganizationSlugAlias,
    Team,
    TeamMember,
)
from app.core.db.models.projects import (
    App,
    AppAdoption,
    Draft,
    Project,
    RegistryEntry,
)
from app.core.db.models.protection import (
    AppProtection,
    ProtectionDefault,
    ProtectionEvent,
)
from app.core.db.models.ratelimit import RateLimitCounter
from app.core.db.models.scopes import Scope, ScopeHealth
from app.core.db.models.security import (
    AcceptedRisk,
    SecurityScan,
    VulnerabilityFinding,
    VulnerabilityRecord,
)

__all__ = [
    "KEY",
    "SHORT",
    "TABLES",
    "AcceptedRisk",
    "Account",
    "AiFixRun",
    "AiResult",
    "AiSettings",
    "AiUsage",
    "ApiToken",
    "ApiTokenClient",
    "App",
    "AppAdoption",
    "AppConfig",
    "AppProtection",
    "AppSnapshot",
    "AuditEvent",
    "AwsLegacyPrefix",
    "BackMerge",
    "Base",
    "ChangeRun",
    "CiHost",
    "CiRun",
    "Deployment",
    "DeploymentEvent",
    "DeploymentStep",
    "DeviceCode",
    "Draft",
    "HostBudget",
    "HostResponse",
    "Invitation",
    "Job",
    "JobLog",
    "Member",
    "OAuthApp",
    "Organization",
    "OrganizationSetting",
    "OrganizationSlugAlias",
    "PluginCheck",
    "PluginOption",
    "Project",
    "ProtectionDefault",
    "ProtectionEvent",
    "PullRequest",
    "RateLimitCounter",
    "RegistryEntry",
    "Release",
    "ReleaseReadiness",
    "Scope",
    "ScopeHealth",
    "SecurityScan",
    "ServiceConnection",
    "Session",
    "SigningKey",
    "SourceHost",
    "Team",
    "TeamMember",
    "TemplateSource",
    "User",
    "Verification",
    "VulnerabilityFinding",
    "VulnerabilityRecord",
    "Worker",
    "now",
]
