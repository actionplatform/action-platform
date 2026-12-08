"""The library release that first ships each remote MCP tool, and how a client's version compares with the one a hosted platform asks for."""

from __future__ import annotations

import re
from collections.abc import Iterable

from action_platform import __version__

UPGRADE = (
    'restart the MCP server with `uvx --refresh --from "action-platform[mcp]" action-platform-mcp --remote`, '
    'or upgrade it with `pip install -U "action-platform[mcp]"` (`pipx upgrade action-platform` under pipx)'
)

SINCE: dict[str, str] = {
    "access_audit": "0.33.0",
    "access_grant": "0.33.0",
    "access_offboard": "0.33.0",
    "access_revoke": "0.33.0",
    "access_sync": "0.33.0",
    "access_who": "0.33.0",
    "add_app": "0.3.0",
    "add_ci_host": "0.34.0",
    "add_service": "0.5.0",
    "add_team_member": "0.6.8",
    "adoption_prompt": "0.49.0",
    "ai_fix_run": "0.52.0",
    "app_branches": "0.3.0",
    "app_commits": "0.3.0",
    "app_context_prompt": "0.49.0",
    "app_info": "0.3.0",
    "app_releases": "0.5.0",
    "app_tags": "0.3.0",
    "apply_overlay": "0.55.0",
    "apply_protection": "0.36.0",
    "assign_project_team": "0.6.8",
    "branch_protection": "0.69.0",
    "cancel_invitation": "0.34.0",
    "change_run": "0.55.0",
    "checkout_branch": "0.5.0",
    "ci_fix_prompt": "0.49.0",
    "commit_changes": "0.5.0",
    "connection_fix_prompt": "0.49.0",
    "create_issue": "0.49.0",
    "create_project": "0.6.8",
    "create_scope": "0.26.0",
    "create_team": "0.6.8",
    "current_context": "0.6.8",
    "delete_project": "0.14.0",
    "delete_scope": "0.34.0",
    "deploy": "0.3.0",
    "deploy_fix_prompt": "0.49.0",
    "diagnose": "0.3.0",
    "fix_with_ai": "0.50.0",
    "get_app_ci": "0.34.0",
    "get_ci_checks": "0.49.0",
    "get_ci_queue": "0.72.0",
    "get_ci_run": "0.72.0",
    "get_ci_run_log": "0.48.0",
    "gitflow_audit": "0.3.0",
    "gitflow_fix_prompt": "0.49.0",
    "github_branch_protection": "0.35.0",
    "github_repo_settings": "0.35.0",
    "import_organization": "0.34.0",
    "init_app": "0.5.0",
    "insights": "0.55.0",
    "install_plan": "0.50.0",
    "invite_member": "0.34.0",
    "job_logs": "0.34.0",
    "job_status": "0.34.0",
    "list_apps": "0.3.0",
    "list_ci_hosts": "0.34.0",
    "list_deployments": "0.19.0",
    "list_freezes": "0.63.0",
    "list_approvals": "0.63.0",
    "decide_approval": "0.63.0",
    "list_hosts": "0.34.0",
    "list_import_organizations": "0.34.0",
    "list_invitations": "0.34.0",
    "list_matrix": "0.3.0",
    "list_members": "0.6.8",
    "list_organizations": "0.6.8",
    "list_projects": "0.6.8",
    "list_scopes": "0.26.0",
    "alerts_list": "0.74.0",
    "logs_query": "0.74.0",
    "logs_tail": "0.74.0",
    "metrics_delivery": "0.73.0",
    "traces_list": "0.74.0",
    "scopes_create": "0.73.0",
    "scopes_delete": "0.73.0",
    "scopes_get": "0.73.0",
    "scopes_list": "0.73.0",
    "scopes_update": "0.73.0",
    "releases_create": "0.73.0",
    "releases_get": "0.73.0",
    "releases_list": "0.73.0",
    "releases_notes": "0.73.0",
    "releases_readiness": "0.73.0",
    "deployments_create": "0.73.0",
    "deployments_get": "0.73.0",
    "deployments_list": "0.73.0",
    "deployments_logs": "0.73.0",
    "deployments_record": "0.73.0",
    "deployments_rollback": "0.73.0",
    "deployments_status": "0.73.0",
    "deployments_wait": "0.73.0",
    "pipelines_checks": "0.73.0",
    "pipelines_get": "0.73.0",
    "pipelines_list": "0.73.0",
    "pipelines_logs": "0.73.0",
    "pipelines_queue": "0.73.0",
    "pipelines_run": "0.73.0",
    "pipelines_runs": "0.73.0",
    "list_teams": "0.6.8",
    "merge_pull_request": "0.49.0",
    "migrate_name": "0.63.0",
    "move_app": "0.56.0",
    "open_pull_request": "0.5.0",
    "open_security_fix_pr": "0.48.0",
    "preview_install": "0.50.0",
    "preview_organization_import": "0.34.0",
    "project_context_prompt": "0.49.0",
    "project_security": "0.46.1",
    "propose_pull_request": "0.5.0",
    "protection_status": "0.36.0",
    "push_branch": "0.49.0",
    "read_manifest": "0.5.0",
    "readiness_fix_prompt": "0.49.0",
    "recheck_readiness": "0.34.0",
    "record_deployment": "0.19.0",
    "release": "0.3.0",
    "release_notes": "0.50.0",
    "release_readiness": "0.34.0",
    "remove_app": "0.3.0",
    "leave_organization": "0.65.0",
    "remove_member": "0.34.0",
    "remove_team_member": "0.34.0",
    "repo_settings": "0.69.0",
    "repo_settings_default": "0.71.0",
    "rollback": "0.50.0",
    "rollback_prompt": "0.49.0",
    "run_ci": "0.34.0",
    "scan_project_security": "0.46.1",
    "security_fix_prompt": "0.47.0",
    "set_app_ci": "0.34.0",
    "set_app_host": "0.34.0",
    "set_cloud": "0.5.0",
    "set_member_role": "0.6.8",
    "set_repo_settings": "0.70.0",
    "set_repo_settings_default": "0.71.0",
    "set_team_member_role": "0.54.0",
    "start_branch": "0.5.0",
    "suggest_adoption": "0.50.0",
    "sync_app": "0.3.0",
    "sync_develop": "0.55.0",
    "template_prompt": "0.49.0",
    "test_ci_host": "0.34.0",
    "test_connection": "0.50.0",
    "update_scope": "0.34.0",
    "whoami": "0.3.0",
    "write_manifest": "0.5.0",
}


def version_key(version: str) -> tuple[int, int, int]:
    numbers = [int(n) for n in re.findall(r"\d+", version.split("-", 1)[0])[:3]]

    major, minor, patch = (numbers + [0, 0, 0])[:3]

    return major, minor, patch


def older(version: str, minimum: str | None) -> bool:
    """Whether `version` comes before `minimum`; never when no minimum is known."""
    return bool(minimum) and version_key(version) < version_key(minimum or "")


def needed(tools: Iterable[str]) -> str:
    """The lowest library release that ships every tool in `tools`."""
    return max((SINCE[t] for t in tools), key=version_key, default="0.0.0")


def outdated(minimum: str | None, version: str = __version__) -> str | None:
    """What to tell the agent when this server's library is older than the platform's `minimum`; None when it is not."""
    if not older(version, minimum):
        return None

    return f"This action-platform MCP server runs {version}; the platform's briefs name tools from {minimum} on, so some of them are missing here. To get them, {UPGRADE}, then reconnect."
