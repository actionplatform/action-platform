"""The public operations of the platform: each is `<resource> <verb>` in the CLI and `<resource>_<verb>` in the MCP, declared once here; a nested resource, such as a service of an app, is `<parent> <resource> <verb>` and `<parent>_<resource>_<verb>`, a parent being one resource or several words, such as `services secrets`."""

from __future__ import annotations

from dataclasses import dataclass, replace
from enum import Enum


class Status(str, Enum):
    """The one lifecycle every deployment, pipeline run and long operation reports, whatever runs it."""

    QUEUED = "queued"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    CANCELED = "canceled"
    WAITING_APPROVAL = "waiting_approval"


WORDS: dict[str, Status] = {
    "queued": Status.QUEUED,
    "running": Status.RUNNING,
    "rolling_back": Status.RUNNING,
    "success": Status.SUCCEEDED,
    "verified": Status.SUCCEEDED,
    "done": Status.SUCCEEDED,
    "failure": Status.FAILED,
    "failed": Status.FAILED,
    "aborted": Status.FAILED,
    "cancelled": Status.CANCELED,
    "canceled": Status.CANCELED,
}

ACTIVE = ("queued", "running", "rolling_back", "waiting")


def status_of(word: str) -> Status | None:
    """The lifecycle status a deployment or job word stands for; None when no mapping is clear."""
    return WORDS.get(word)


def shown(word: str) -> str:
    """What a user reads for a deployment or job word: the lifecycle status, or the word itself when none is clear."""
    status = status_of(word)

    return status.value if status else word


@dataclass(frozen=True)
class Operation:
    resource: str
    verb: str
    mutating: bool
    legacy_cli: tuple[str, ...] = ()
    legacy_mcp: tuple[str, ...] = ()
    parent: str = ""

    @property
    def path(self) -> tuple[str, ...]:
        return (*self.parent.split(), self.resource)

    @property
    def key(self) -> str:
        return "_".join(self.path)

    @property
    def tool(self) -> str:
        return f"{self.key}_{self.verb}"

    @property
    def command(self) -> str:
        return " ".join((*self.path, self.verb))


READS = "read"
WRITES = "write"

SPEC: dict[str, dict[str, str]] = {
    "releases": {
        "create": WRITES,
        "list": READS,
        "get": READS,
        "notes": WRITES,
        "readiness": READS,
        "prompt": READS,
        "recheck": WRITES,
    },
    "deployments": {
        "create": WRITES,
        "list": READS,
        "get": READS,
        "status": READS,
        "logs": READS,
        "wait": READS,
        "rollback": WRITES,
        "destroy": WRITES,
        "record": WRITES,
        "readiness": READS,
        "approvals": READS,
        "decide": WRITES,
        "migrate": WRITES,
        "prompt": READS,
        "brief": READS,
        "freezes": READS,
    },
    "pipelines": {
        "list": READS,
        "get": READS,
        "runs": READS,
        "run": WRITES,
        "logs": READS,
        "cancel": WRITES,
        "retry": WRITES,
        "queue": READS,
        "checks": READS,
        "link": READS,
        "prompt": READS,
    },
    "scopes": {
        "list": READS,
        "get": READS,
        "create": WRITES,
        "update": WRITES,
        "delete": WRITES,
    },
    "organizations": {
        "candidates": READS,
        "preview": READS,
        "import": WRITES,
        "whoami": READS,
        "list": READS,
        "leave": WRITES,
    },
    "projects": {
        "hooks": WRITES,
        "init": WRITES,
        "push": WRITES,
        "install": WRITES,
        "get": READS,
        "preview": READS,
        "plan": READS,
        "delete": WRITES,
        "list": READS,
        "prompt": READS,
        "create": WRITES,
        "assign": WRITES,
        "archive": WRITES,
    },
    "teams": {
        "list": READS,
        "create": WRITES,
        "update": WRITES,
        "delete": WRITES,
    },
    "members": {
        "list": READS,
        "role": WRITES,
        "remove": WRITES,
    },
    "apps": {
        "diagnose": READS,
        "cloud": WRITES,
        "adopt": READS,
        "suggest": WRITES,
        "list": READS,
        "add": WRITES,
        "remove": WRITES,
        "move": WRITES,
        "sync": WRITES,
        "get": READS,
        "prompt": READS,
        "init": WRITES,
        "apply": WRITES,
        "change": READS,
        "manifest": READS,
        "configure": WRITES,
        "context": READS,
        "commits": READS,
        "tags": READS,
        "archive": WRITES,
    },
    "branches": {
        "rules": READS,
        "start": WRITES,
        "audit": READS,
        "push": WRITES,
        "commit": WRITES,
        "prompt": READS,
        "list": READS,
        "checkout": WRITES,
        "sync": WRITES,
        "issue": WRITES,
        "protection": READS,
        "protect": WRITES,
        "prune": WRITES,
    },
    "pull_requests": {
        "propose": READS,
        "open": WRITES,
        "fix": WRITES,
        "status": READS,
        "merge": WRITES,
    },
    "access": {
        "audit": READS,
        "who": READS,
        "grant": WRITES,
        "revoke": WRITES,
        "offboard": WRITES,
        "sync": WRITES,
    },
    "security": {
        "branches": READS,
        "settings": READS,
        "configure": WRITES,
        "defaults": READS,
        "standardize": WRITES,
        "list": READS,
        "scan": WRITES,
        "prompt": READS,
        "open": WRITES,
    },
    "context": {
        "list": READS,
        "get": READS,
        "search": READS,
        "create": WRITES,
        "update": WRITES,
        "delete": WRITES,
        "proposals": READS,
        "save": WRITES,
        "discard": WRITES,
    },
    "agent_sessions": {
        "list": READS,
        "get": READS,
        "create": WRITES,
        "update": WRITES,
        "close": WRITES,
        "events": READS,
        "record": WRITES,
        "visibility": READS,
        "set_visibility": WRITES,
    },
    "events": {
        "follow": READS,
        "poll": READS,
    },
    "live": {"push": WRITES, "status": READS},
    "templates": {
        "list": READS,
        "prompt": READS,
    },
    "services": {"add": WRITES, "list": READS},
    "feedback": {"send": WRITES},
    "hub": {
        "search": READS,
        "info": READS,
        "lint": READS,
        "publish": WRITES,
        "install": WRITES,
        "export": READS,
        "yank": WRITES,
    },
    "secrets": {"connections": READS},
    "logs": {"query": READS, "tail": READS},
    "metrics": {"query": READS, "delivery": READS},
    "traces": {"list": READS, "get": READS},
    "alerts": {"list": READS, "get": READS},
}

NESTED: dict[str, dict[str, dict[str, str]]] = {
    "branches": {"worktrees": {"remove": WRITES}},
    "plugins": {"options": {"update": WRITES}},
    "secrets": {"policy": {"get": READS, "update": WRITES}},
    "services secrets": {"tokens": {"list": READS, "create": WRITES, "delete": WRITES}},
    "members": {
        "invitations": {
            "list": READS,
            "create": WRITES,
            "delete": WRITES,
        },
    },
    "teams": {
        "members": {
            "add": WRITES,
            "update": WRITES,
            "remove": WRITES,
        },
    },
    "services": {
        "secrets": {
            "list": READS,
            "get": READS,
            "create": WRITES,
            "update": WRITES,
            "delete": WRITES,
            "retry": WRITES,
            "log": READS,
        },
    },
}

LEGACY_CLI: dict[str, tuple[str, ...]] = {
    "services_add": ("service add",),
    "services_list": ("service list",),
    "context_create": ("context add",),
    "context_update": ("context edit",),
    "context_delete": ("context remove",),
    "branches_issue": ("issue",),
    "branches_start": ("branch",),
    "branches_push": ("push",),
    "branches_audit": ("gitflow audit",),
    "branches_rules": ("gitflow rules",),
    "pull_requests_open": ("pr",),
    "pull_requests_merge": ("merge",),
    "releases_create": ("release",),
    "releases_readiness": ("readiness",),
    "deployments_create": ("deploy",),
    "deployments_rollback": ("rollback",),
    "deployments_destroy": ("destroy",),
    "deployments_record": ("deploy-record",),
    "deployments_migrate": ("deployments migrate-name",),
    "metrics_delivery": ("insights",),
    "apps_get": ("app info",),
    "services_secrets_list": ("secrets list",),
    "services_secrets_create": ("secrets set",),
    "services_secrets_delete": ("secrets delete",),
    "services_secrets_retry": ("secrets retry",),
    "services_secrets_log": ("secrets log",),
    "services_secrets_tokens_list": ("secrets tokens",),
    "services_secrets_tokens_create": ("secrets issue",),
    "services_secrets_tokens_delete": ("secrets revoke",),
    "secrets_policy_update": ("secrets cap",),
}

LEGACY_CLI_GROUPS: dict[str, str] = {
    "service": "services",
    "app": "apps",
    "ci": "pipelines",
    "jobs": "admin jobs",
    "connection": "admin connection",
    "github": "host settings",
    "protection": "host protection",
}

LEGACY_MCP: dict[str, tuple[str, ...]] = {
    "context_create": ("context_add",),
    "context_update": ("context_edit",),
    "context_delete": ("context_remove",),
    "metrics_delivery": ("insights",),
    "scopes_list": ("list_scopes",),
    "scopes_create": ("create_scope",),
    "scopes_update": ("update_scope",),
    "scopes_delete": ("delete_scope",),
    "releases_create": ("release",),
    "releases_list": ("app_releases",),
    "releases_notes": ("release_notes",),
    "releases_readiness": ("release_readiness",),
    "deployments_create": ("deploy",),
    "deployments_list": ("list_deployments",),
    "deployments_rollback": ("rollback",),
    "deployments_record": ("record_deployment",),
    "deployments_readiness": ("readiness",),
    "pipelines_runs": ("ci_runs",),
    "pipelines_get": ("ci_run", "get_ci_run"),
    "pipelines_logs": ("ci_log", "get_ci_run_log"),
    "pipelines_queue": ("ci_queue", "get_ci_queue"),
    "pipelines_run": ("run_ci",),
    "pipelines_checks": ("get_ci_checks",),
    "organizations_whoami": ("whoami",),
    "organizations_list": ("list_organizations",),
    "organizations_leave": ("leave_organization",),
    "organizations_import": ("import_organization",),
    "organizations_preview": ("preview_organization_import",),
    "organizations_candidates": ("list_import_organizations",),
    "projects_list": ("list_projects",),
    "projects_create": ("create_project",),
    "projects_delete": ("delete_project",),
    "projects_prompt": ("project_context_prompt",),
    "projects_assign": ("assign_project_team",),
    "projects_preview": ("preview_install",),
    "projects_plan": ("install_plan",),
    "projects_init": ("init_project",),
    "projects_push": ("push_project",),
    "projects_install": ("install_platform",),
    "projects_get": ("project_info",),
    "projects_hooks": ("install_hooks",),
    "teams_list": ("list_teams",),
    "teams_create": ("create_team",),
    "teams_members_add": ("teams_add", "add_team_member"),
    "teams_members_remove": ("teams_remove", "remove_team_member"),
    "teams_members_update": ("teams_role", "set_team_member_role"),
    "members_list": ("list_members",),
    "members_role": ("set_member_role",),
    "members_remove": ("remove_member",),
    "members_invitations_list": ("members_invitations", "list_invitations"),
    "members_invitations_create": ("members_invite", "invite_member"),
    "members_invitations_delete": ("members_cancel", "cancel_invitation"),
    "apps_list": ("list_apps",),
    "apps_add": ("add_app",),
    "apps_remove": ("remove_app",),
    "apps_move": ("move_app",),
    "apps_sync": ("sync_app",),
    "apps_get": ("app_info",),
    "apps_prompt": ("app_context_prompt",),
    "apps_init": ("init_app",),
    "apps_context": ("current_context",),
    "apps_commits": ("app_commits",),
    "apps_tags": ("app_tags",),
    "apps_manifest": ("read_manifest",),
    "apps_configure": ("write_manifest",),
    "apps_cloud": ("set_cloud", "cloud_set"),
    "services_add": ("apps_service", "add_service", "service_add"),
    "apps_diagnose": ("diagnose",),
    "apps_apply": ("apply_overlay",),
    "apps_change": ("change_run",),
    "apps_adopt": ("adoption_prompt",),
    "apps_suggest": ("suggest_adoption",),
    "branches_list": ("app_branches",),
    "branches_start": ("start_branch",),
    "branches_checkout": ("checkout_branch",),
    "branches_push": ("push_branch",),
    "branches_sync": ("sync_develop",),
    "branches_commit": ("commit_changes",),
    "branches_issue": ("create_issue",),
    "branches_audit": ("gitflow_audit",),
    "branches_rules": ("gitflow_rules",),
    "branches_prompt": ("gitflow_fix_prompt", "branches_fix"),
    "branches_protection": ("protection_status",),
    "branches_protect": ("apply_protection",),
    "pull_requests_propose": ("propose_pull_request",),
    "pull_requests_open": ("open_pull_request",),
    "pull_requests_merge": ("merge_pull_request",),
    "pull_requests_fix": ("fix_with_ai",),
    "pull_requests_status": ("ai_fix_run",),
    "deployments_migrate": ("migrate_name",),
    "deployments_freezes": ("list_freezes",),
    "deployments_approvals": ("list_approvals",),
    "deployments_decide": ("decide_approval",),
    "deployments_prompt": ("deploy_fix_prompt", "deployments_fix"),
    "deployments_brief": ("rollback_prompt",),
    "releases_prompt": ("readiness_fix_prompt", "releases_fix"),
    "releases_recheck": ("recheck_readiness",),
    "pipelines_prompt": ("ci_fix_prompt", "pipelines_fix"),
    "pipelines_link": ("get_app_ci",),
    "security_list": ("project_security",),
    "security_scan": ("scan_project_security",),
    "security_prompt": ("security_fix_prompt", "security_fix"),
    "security_open": ("open_security_fix_pr",),
    "security_branches": ("branch_protection", "github_branch_protection"),
    "security_settings": ("repo_settings", "github_repo_settings"),
    "security_configure": ("set_repo_settings",),
    "security_defaults": ("repo_settings_default",),
    "security_standardize": ("set_repo_settings_default",),
    "templates_list": ("list_matrix",),
    "templates_prompt": ("template_prompt",),
    "services_secrets_list": ("secrets_list",),
    "services_secrets_create": ("secrets_set",),
    "services_secrets_delete": ("secrets_delete",),
    "services_secrets_retry": ("secrets_retry",),
    "services_secrets_log": ("secrets_log",),
    "services_secrets_tokens_list": ("secrets_tokens",),
    "services_secrets_tokens_delete": ("secrets_revoke",),
    "secrets_policy_get": ("secrets_policy",),
    "secrets_policy_update": ("secrets_cap",),
}


def declare(
    spec: dict[str, dict[str, str]],
    nested: dict[str, dict[str, dict[str, str]]],
    legacy_cli: dict[str, tuple[str, ...]],
    legacy_mcp: dict[str, tuple[str, ...]],
) -> dict[str, Operation]:
    """Every operation of a spec and of its nested resources, keyed by tool name, with the old names each keeps."""
    found = [
        Operation(resource=resource, verb=verb, mutating=kind == WRITES)
        for resource, verbs in spec.items()
        for verb, kind in verbs.items()
    ]
    found += [
        Operation(resource=resource, verb=verb, mutating=kind == WRITES, parent=parent)
        for parent, resources in nested.items()
        for resource, verbs in resources.items()
        for verb, kind in verbs.items()
    ]

    return {
        op.tool: replace(
            op,
            legacy_cli=legacy_cli.get(op.tool, ()),
            legacy_mcp=legacy_mcp.get(op.tool, ()),
        )
        for op in found
    }


OPERATIONS: dict[str, Operation] = declare(SPEC, NESTED, LEGACY_CLI, LEGACY_MCP)

RESOURCES = tuple(SPEC)

NESTED_RESOURCES = tuple(
    f"{parent}_{resource}".replace(" ", "_")
    for parent, resources in NESTED.items()
    for resource in resources
)


def operation(resource: str, verb: str, parent: str = "") -> Operation:
    """The declared operation, `parent` naming the resource a nested one lives under; an undeclared one is a bug in the caller, not a user error."""
    key = f"{parent}_{resource}".replace(" ", "_") if parent else resource

    return OPERATIONS[f"{key}_{verb}"]


def resource_of(tool: str) -> str | None:
    """The resource a `<resource>_<verb>` name starts with, whatever that resource's own underscores, a nested one as `<parent>_<resource>`; None when no declared resource does."""
    for resource in sorted((*RESOURCES, *NESTED_RESOURCES), key=len, reverse=True):
        if tool.startswith(f"{resource}_"):
            return resource

    return None


def of_resource(resource: str) -> tuple[Operation, ...]:
    return tuple(op for op in OPERATIONS.values() if op.key == resource)
