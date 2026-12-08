"""Action Platform abstract base classes."""

from action_platform.core.service_access.provider import AccessProvider

from .ai import (
    AIInput,
    AIProvider,
    AIProviderError,
    AIRequest,
    AIResult,
    AIUsage,
)
from .branch_protection import BranchProtection
from .changelog_renderer import ChangelogRenderer
from .ci_runner import CIRunner
from .deploy_target import DeployTarget
from .observe_driver import ObserveDriver
from .options import Credential, Options
from .plugin import (
    Connection,
    ConnectionCheck,
    ConnectionStatus,
    Option,
    Plugin,
    Surface,
)
from .release_strategy import ReleaseStrategy
from .repo_view import RepoView
from .source_host import (
    CreatesIssues,
    LabelsPullRequests,
    LandsPullRequests,
    ListsOpenPullRequests,
    ListsPullRequests,
    MergesPullRequests,
    PublishesReleases,
    ReadiesPullRequests,
    ReadsRepository,
    ReadsTree,
    ReviewsPullRequests,
    SourceHost,
    SupportsRepoCreation,
    SupportsRepoDeletion,
    UpdatesPullRequests,
    WritesRepository,
)
from .target_operations import TargetOperations
from .template_store import TemplateStore
from .working_copy import WorkingCopy

__all__ = [
    "AIInput",
    "AIProvider",
    "AIProviderError",
    "AIRequest",
    "AIResult",
    "AIUsage",
    "AccessProvider",
    "BranchProtection",
    "CIRunner",
    "ChangelogRenderer",
    "Connection",
    "ConnectionCheck",
    "ConnectionStatus",
    "CreatesIssues",
    "Credential",
    "DeployTarget",
    "LabelsPullRequests",
    "ListsOpenPullRequests",
    "ListsPullRequests",
    "MergesPullRequests",
    "ObserveDriver",
    "UpdatesPullRequests",
    "Option",
    "Options",
    "Plugin",
    "PublishesReleases",
    "ReadiesPullRequests",
    "ReadsRepository",
    "ReadsTree",
    "ReviewsPullRequests",
    "ReleaseStrategy",
    "RepoView",
    "SourceHost",
    "SupportsRepoCreation",
    "SupportsRepoDeletion",
    "Surface",
    "TargetOperations",
    "TemplateStore",
    "WorkingCopy",
    "LandsPullRequests",
    "WritesRepository",
]
