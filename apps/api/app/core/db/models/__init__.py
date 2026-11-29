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
from app.core.db.models.scopes import Scope
from app.core.db.models.security import (
    AcceptedRisk,
    SecurityScan,
    VulnerabilityFinding,
    VulnerabilityRecord,
)

__all__ = [
    "AcceptedRisk",
    "AiFixRun",
    "AiResult",
    "AiSettings",
    "AiUsage",
    "Account",
    "ApiToken",
    "ApiTokenClient",
    "App",
    "AppAdoption",
    "AppConfig",
    "AppProtection",
    "AppSnapshot",
    "ChangeRun",
    "CiHost",
    "CiRun",
    "Deployment",
    "DeploymentEvent",
    "DeploymentStep",
    "BackMerge",
    "Base",
    "DeviceCode",
    "Draft",
    "HostBudget",
    "HostResponse",
    "Invitation",
    "Job",
    "JobLog",
    "KEY",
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
    "RegistryEntry",
    "Release",
    "Scope",
    "SecurityScan",
    "ReleaseReadiness",
    "SHORT",
    "Session",
    "SigningKey",
    "ServiceConnection",
    "SourceHost",
    "TABLES",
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
