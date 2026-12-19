"""action_platform.mcp.tools.remote — every tool reaches the hosted API through the Remote client with the expected call."""

from __future__ import annotations

import asyncio
import json
import unittest
from typing import Any, get_type_hints

from pydantic import TypeAdapter

from action_platform import __version__
from action_platform.remote.client import Remote
from tests.mcp.support import HAS_MCP

if HAS_MCP:
    from mcp.server.mcpserver.exceptions import ToolError, UnexpectedToolError
from tests.support import TempCase, git, repo_with_origin

LISTS = {
    "apps",
    "invitations",
    "readiness",
    "hosts",
    "ci_hosts",
    "commits",
    "branches",
    "tags",
    "releases",
    "deploy",
    "diagnose",
    "organizations",
    "projects",
    "teams",
    "members",
}


APP = {"id": "a1", "name": "orders", "url": "https://x/y.git", "default_branch": "main"}
CREATED = {"id": "n1", "name": "New", "slug": "new"}
FLOW = {"branch": "feature/1", "base": "develop", "pushed": True}
PR = {"head": "feature/1", "base": "develop", "title": "t", "body": "b", "commits": []}
SHAPES: dict[str, Any] = {
    "archive_project": {"id": "p1", "name": "Shop", "slug": "shop", "apps": []},
    "archive_app": {"id": "d1", "registry_id": "a1", "name": "orders"},
    "add_app": {"id": "d1", "registry_id": "a1", "name": "orders"},
    "init": {"id": "d1", "registry_id": "a1", "name": "orders", "pushed": True},
    "remove_app": {"removed": ["d1"], "repositories": []},
    "record_deployment": {
        "id": "x1",
        "target": "web",
        "kind": "docker",
        "version": "1.3.0",
        "status": "verified",
        "executor": "manual",
    },
    "migrate_name": {
        "scope": "prod",
        "old_prefix": "ap-acme-shop-orders",
        "new_prefix": "ap-acme-orders",
        "targets": [{"target": "api", "kind": "aws/lambda", "version": "1.2.3"}],
        "dry_run": True,
    },
    "removal": {
        "id": "d1",
        "registry_id": "a1",
        "name": "orders",
        "scopes": 2,
        "deployments": 3,
        "manifest": False,
        "lost": ["2 scopes", "3 deployments", "the CI link"],
        "warnings": [
            "this app can't be registered again without installing the platform on the repository"
        ],
    },
    "move_apps": {
        "dry_run": True,
        "project": {"id": "p2", "name": "Ops", "slug": "ops"},
        "apps": [
            {
                "id": "d1",
                "registry_id": "a1",
                "name": "orders",
                "from_project": {"id": "p1", "name": "Shop", "slug": "shop"},
                "to_project": {"id": "p2", "name": "Ops", "slug": "ops"},
                "moved": True,
            }
        ],
    },
    "delete_project": {"removed": ["d1"], "repositories": []},
    "sync_app": APP,
    "checkout": {"branch": "develop"},
    "app": {**APP, "branch": "main", "clean": True},
    "app_context_prompt": "# Work on orders\n",
    "gitflow": {"branch": "main", "ok": True, "checked_commits": 0, "problems": []},
    "release": {"current": "1.0.0", "next": "1.1.0", "changelog": "", "dry_run": True},
    "start_branch": FLOW,
    "propose_pr": PR,
    "open_pr": {"number": 1, "url": "https://x/pr/1"},
    "merge_pr": {
        "number": 7,
        "url": "https://x/pr/7",
        "head": "feature/1",
        "base": "develop",
        "sha": "abc",
        "method": "squash",
        "problems": [],
        "ok": True,
        "dry_run": True,
        "merged": False,
    },
    "sync_develop": {
        "dry_run": True,
        "stable": "main",
        "develop": True,
        "mode": "auto",
        "behind": [{"sha": "h1abcdef", "subject": "fix(auth): expiry"}],
        "branch": "chore/sync-main-m1abcde",
        "open": None,
    },
    "prune_branches": {"dry_run": True, "total": 0, "apps": []},
    "create_issue": {"number": 42, "url": "https://x/issues/42"},
    "push_branch": {
        "branch": "bugfix/9-lockfile",
        "created": True,
        "commits": ["fix(deps): relock"],
        "pull_request": {"number": 3, "url": "https://x/pr/3", "existing": True},
    },
    "manifest": {"content": "[project]\n"},
    "write_manifest": {},
    "export_manifest": {"content": "[project]\n", "mirrored": True},
    "set_cloud": {},
    "add_service": {},
    "commit": {"sha": "abc", "branch": "feature/1", "pushed": True},
    "create_project": CREATED,
    "create_team": CREATED,
    "update_team": CREATED,
    "add_team_member": {"ok": True},
    "set_team_member_role": {"ok": True},
    "assign_project_team": {"ok": True},
    "set_member_role": {"ok": True},
    "matrix": {"projects": [], "clouds": [], "services": []},
    "template_prompt": "# Create an app from the fastapi template\n",
    "invite": {
        "id": "i1",
        "email": "b@x.io",
        "role": "viewer",
        "status": "pending",
        "expires_at": "2026-12-01T00:00:00",
        "created_at": "2026-11-24T00:00:00",
        "inviter": "Ana",
    },
}
SCOPES = {
    "items": [
        {
            "id": "s1",
            "name": "prod",
            "kind": "web",
            "criticality": "high",
            "created_at": "2026-11-24T00:00:00",
        }
    ],
    "kinds": ["web"],
    "criticalities": ["high"],
}
CI = {"link": {"kind": "jenkins", "ci_host_id": "c1", "job": "app"}, "runs": []}
QUEUED = {"job": "j1", "poll": "/api/v1/jobs/j1", "status": "queued"}
SHAPES.update(
    {
        "fix_with_ai": {"job_id": "j1", "mode": "ci", "status": "queued"},
        "ai_fix_run": {
            "job_id": "j1",
            "app_id": "d1",
            "kind": "security_fix_ai",
            "mode": "ci",
            "status": "waiting_ci",
            "attempt": 1,
            "max_attempts": 3,
            "usage": {"input_tokens": 1, "output_tokens": 1},
            "created_at": "2026-11-29T06:00:00",
        },
        "start_change_run": {
            "id": "r1",
            "mode": "automatic",
            "status": "queued",
            "title": "Apply the aws-lambda deploy overlay",
            "created_at": "2026-11-29T06:00:00",
        },
        "change_run": {
            "id": "r1",
            "mode": "automatic",
            "status": "queued",
            "title": "Apply the aws-lambda deploy overlay",
            "created_at": "2026-11-29T06:00:00",
        },
        "scopes": SCOPES,
        "create_scope": SCOPES,
        "update_scope": SCOPES,
        "delete_scope": SCOPES,
        "check_readiness": {"jobs": ["j1"], "readiness": []},
        "deploy_later": QUEUED,
        "job": {"id": "j1", "kind": "deploy", "status": "running"},
        "wait_job": {"id": "j1", "kind": "deploy", "status": "done", "result": {}},
        "scan_project_security": {"jobs": ["j1"]},
        "project_security": {"summary": {}, "filters": {}},
        "job_logs": {"lines": [], "next": 0, "status": "running", "finished": False},
        "app_ci": CI,
        "sync_app_ci": CI,
        "link_app_ci": CI["link"],
        "run_ci": {"id": "7", "ref": "main"},
        "cancel_ci_run": {"number": 7, "action": "cancel"},
        "retry_ci_run": {"number": 7, "action": "retry"},
        "ci_log": {"text": "boom", "next_start": 4, "more": False},
        "ci_run": {
            "run": {"job": "app", "number": 9, "status": "queued"},
            "job": {"name": "app", "kind": "ci", "label": "CI"},
            "waiting": "Waiting for next available executor",
        },
        "ci_queue": {
            "id": "c1",
            "name": "Jenkins",
            "kind": "jenkins",
            "queue": [{"why": "Waiting for next available executor"}],
            "executors": [{"node": "built-in", "busy": False}],
        },
        "ci_fix_prompt": "# Fix the failed CI run #9 of orders\n",
        "ci_checks": {
            "kind": "github_actions",
            "ref": "main",
            "checks": [{"name": "test", "status": "failure", "run": 9, "job": "12"}],
        },
        "ci_pipelines": {
            "kind": "gitlab_ci",
            "jobs": [],
            "runs": [
                {"job": "app", "number": 9, "status": "failure"},
                {"job": "app", "number": 8, "status": "failure"},
            ],
        },
        "add_ci_host": {
            "id": "c1",
            "kind": "jenkins",
            "name": "Jenkins",
            "base_url": "https://ci.example.com",
            "created_at": "2026-11-24T00:00:00",
        },
        "test_ci_host": {"ok": True},
        "test_connection": {"plugin": "dokploy", "status": "connected"},
        "set_app_host": {"source_host_id": "h1"},
        "protection_default": {"enforce": True},
        "set_protection_default": {"enforce": True},
        "import_organizations": {"organizations": []},
        "import_preview": {
            "organization": "acme",
            "repositories": [],
            "teams": [],
            "people": [],
        },
        "import_organization": QUEUED,
        "preview_install": QUEUED,
        "start_ai_task": {"job_id": "j9", "task": "adoption"},
        "ai_task_job": {"job_id": "j9", "task": "adoption", "status": "queued"},
        "install_plan": {"job": "j1", "apps": []},
    }
)
NOTHING = {
    "remove_member",
    "remove_team_member",
    "delete_team",
    "cancel_invitation",
    "leave_organization",
}


class FakeRemote:
    server = "https://p.example"

    def __init__(self) -> None:
        self.calls: list[tuple[str, tuple, dict]] = []
        self.apps_rows: list[dict] = []
        self.projects_rows: list[dict] = []
        self.team_rows: list[dict] = []
        self.readiness_rows: list[dict] = []
        self.pipelines_empty = False
        self.deployments_rows: list[dict] = []
        self.hosts_rows: list[dict] = [
            {
                "id": "h1",
                "kind": "github",
                "name": "GitHub · me",
                "default_owner": "acme",
                "auth_kind": "oauth",
                "created_at": "2026-11-28T00:00:00Z",
            }
        ]

    def __getattr__(self, name: str):
        answers = TypeAdapter(get_type_hints(getattr(Remote, name))["return"])

        def method(*args, **kwargs):
            self.calls.append((name, args, kwargs))

            return answers.validate_python(self.answer(name))

        return method

    def answer(self, name: str) -> Any:
        if name == "whoami":
            return {
                "user": {"email": "me@example.com", "name": "Me"},
                "organization": {"id": "o1", "name": "Acme"},
                "role": "member",
                "role_label": "Member",
                "teams": [
                    {
                        "id": "t1",
                        "name": "Core",
                        "role": "deployer",
                        "role_label": "Deployer",
                    }
                ],
                "scope": ["read", "write"],
                "permissions": {"app.release": False, "app.configure": True},
                "project": None,
                "app": None,
                "min_client_version": "999.0.0",
            }

        if name == "apps" and self.apps_rows:
            return self.apps_rows

        if name == "projects" and self.projects_rows:
            return self.projects_rows

        if name == "teams" and self.team_rows:
            return self.team_rows

        if name == "readiness" and self.readiness_rows:
            return self.readiness_rows

        if name == "hosts":
            return self.hosts_rows

        if name == "deployments":
            return {"targets": [], "deployments": self.deployments_rows}

        if name == "ci_pipelines" and self.pipelines_empty:
            return {"kind": "gitlab_ci", "jobs": [], "runs": []}

        if name in LISTS:
            return []

        if name in NOTHING:
            return None

        return SHAPES.get(name, {"called": name})


CASES: list[tuple[str, dict[str, Any], str, tuple, dict]] = [
    ("list_apps", {}, "apps", (), {"organization": None}),
    (
        "projects_archive",
        {"project": "shop"},
        "archive_project",
        ("p1", True, None),
        {},
    ),
    (
        "projects_archive",
        {"project": "p1", "archived": False},
        "archive_project",
        ("p1", False, None),
        {},
    ),
    ("apps_archive", {"id": "a1"}, "archive_app", ("p1", "d1", True, None), {}),
    (
        "apps_archive",
        {"id": "a1", "archived": False},
        "archive_app",
        ("p1", "d1", False, None),
        {},
    ),
    (
        "projects_list",
        {"archived": "only"},
        "projects",
        (),
        {"organization": None, "archived": "only"},
    ),
    (
        "migrate_name",
        {"id": "a1", "target": "api", "scope": "prod"},
        "migrate_name",
        ("p1", "d1", "api", "prod", True),
        {},
    ),
    (
        "fix_with_ai",
        {"project": "shop", "app": "orders", "kind": "security"},
        "fix_with_ai",
        ("p1", "d1", "security_fix_ai", None, "", None, None),
        {},
    ),
    (
        "fix_with_ai",
        {"project": "shop", "app": "orders", "kind": "security", "pull_request": 77},
        "fix_with_ai",
        ("p1", "d1", "security_fix_ai", None, "", 77, None),
        {},
    ),
    (
        "fix_with_ai",
        {"project": "p1", "app": "a1", "kind": "ci", "run": 12, "job": "ci.yml"},
        "fix_with_ai",
        ("p1", "d1", "ci_fix_ai", 12, "ci.yml", None, None),
        {},
    ),
    (
        "ai_fix_run",
        {"project": "shop", "app": "orders", "job_id": "j1"},
        "ai_fix_run",
        ("p1", "d1", "j1", None),
        {},
    ),
    (
        "apply_overlay",
        {"project": "shop", "app": "orders", "overlay": "aws/lambda"},
        "start_change_run",
        ("p1", "d1", None, "aws/lambda", False, None, None),
        {},
    ),
    (
        "apply_overlay",
        {
            "project": "shop",
            "app": "orders",
            "mode": "automatic",
            "release": True,
            "scope": "prod",
        },
        "start_change_run",
        ("p1", "d1", "automatic", None, True, "prod", None),
        {},
    ),
    (
        "change_run",
        {"project": "shop", "app": "orders", "run_id": "r1"},
        "change_run",
        ("p1", "d1", "r1", None),
        {},
    ),
    (
        "add_app",
        {"project": "p1", "url": "https://x/y.git"},
        "add_app",
        ("p1", "https://x/y.git", None, None),
        {},
    ),
    (
        "add_app",
        {
            "project": "shop",
            "url": "https://x/y.git",
            "install_type": "web",
            "install_ci": "gitlab",
        },
        "add_app",
        ("p1", "https://x/y.git", {"type": "web", "ci": "gitlab"}, None),
        {},
    ),
    (
        "add_app",
        {
            "project": "shop",
            "url": "https://x/y.git",
            "install_type": "automation",
            "install_language": "shell",
        },
        "add_app",
        (
            "p1",
            "https://x/y.git",
            {"type": "automation", "ci": None, "language": "shell"},
            None,
        ),
        {},
    ),
    ("remove_app", {"id": "a1"}, "removal", ("p1", "d1", None), {}),
    (
        "remove_app",
        {"id": "a1", "dry_run": False},
        "remove_app",
        ("p1", "d1", False, None),
        {},
    ),
    (
        "move_app",
        {"id": "a1", "project": "ops"},
        "move_apps",
        (["a1"], "ops", True),
        {},
    ),
    (
        "move_app",
        {"ids": ["a1", "a2"], "project": "p2", "dry_run": False},
        "move_apps",
        (["a1", "a2"], "p2", False),
        {},
    ),
    (
        "remove_app",
        {"id": "a1", "repository": True, "dry_run": False},
        "remove_app",
        ("p1", "d1", True, None),
        {},
    ),
    ("delete_project", {"project": "shop"}, "delete_project", ("p1", False, None), {}),
    ("sync_app", {"id": "a1"}, "sync_app", ("a1",), {"reset": False}),
    ("sync_app", {"id": "a1", "reset": True}, "sync_app", ("a1",), {"reset": True}),
    ("app_info", {"id": "a1"}, "app", ("a1",), {}),
    ("app_context_prompt", {"id": "a1"}, "app_context_prompt", ("p1", "d1", None), {}),
    ("gitflow_audit", {"id": "a1"}, "gitflow", ("a1",), {}),
    ("app_commits", {"id": "a1", "limit": 3}, "commits", ("a1", 3), {}),
    ("app_branches", {"id": "a1"}, "branches", ("p1", "d1", None), {}),
    (
        "branches_prune",
        {"id": "a1"},
        "prune_branches",
        ("p1", "d1", True, False, None, None),
        {},
    ),
    ("app_tags", {"id": "a1"}, "tags", ("a1",), {}),
    ("releases_list", {"id": "a1"}, "releases", ("a1",), {}),
    ("app_releases", {"id": "a1"}, "releases", ("a1",), {}),
    (
        "releases_create",
        {"id": "a1"},
        "release",
        ("a1", "patch", True, None, None),
        {},
    ),
    ("release", {"id": "a1"}, "release", ("a1", "patch", True, None, None), {}),
    (
        "releases_create",
        {"id": "a1", "level": "minor", "dry_run": False, "branch": "main"},
        "release",
        ("a1", "minor", False, "main", None),
        {},
    ),
    (
        "releases_create",
        {"id": "a1", "level": "minor", "component": "api"},
        "release",
        ("a1", "minor", True, None, "api"),
        {},
    ),
    (
        "deployments_create",
        {"id": "a1"},
        "deploy",
        ("a1", None, True, None),
        {"reason": None, "skip_gates": ()},
    ),
    ("diagnose", {"id": "a1"}, "diagnose", ("a1", None), {}),
    (
        "deployments_rollback",
        {"id": "a1", "target": "lambda", "stage": "prod", "version": "1.3.0"},
        "deploy",
        ("a1", "prod", True, "v1.3.0"),
        {"target": "lambda", "reason": None},
    ),
    (
        "rollback",
        {
            "id": "a1",
            "target": "lambda",
            "stage": "prod",
            "version": "web/v1.3.0",
            "dry_run": False,
            "background": True,
        },
        "deploy_later",
        ("a1", "prod", "web/v1.3.0", "lambda", None),
        {},
    ),
    (
        "start_branch",
        {"id": "a1", "kind": "feature", "code": "42"},
        "start_branch",
        ("a1", "feature", "42", None, True),
        {},
    ),
    (
        "checkout_branch",
        {"id": "a1", "branch": "develop"},
        "checkout",
        ("a1", "develop"),
        {},
    ),
    ("propose_pull_request", {"id": "a1"}, "propose_pr", ("a1", None, None), {}),
    (
        "open_pull_request",
        {"id": "a1", "title": "feat: x", "draft": True},
        "open_pr",
        ("a1", None, "feat: x", None, True),
        {},
    ),
    (
        "merge_pull_request",
        {"id": "a1", "number": 7},
        "merge_pr",
        ("a1", 7, True),
        {},
    ),
    (
        "sync_develop",
        {"id": "a1"},
        "sync_develop",
        ("a1", True),
        {"organization": None},
    ),
    (
        "sync_develop",
        {"id": "a1", "dry_run": False, "organization": "acme"},
        "sync_develop",
        ("a1", False),
        {"organization": "acme"},
    ),
    (
        "create_issue",
        {"id": "a1", "title": "fix(deps): bump axios", "labels": ["security"]},
        "create_issue",
        ("a1", "fix(deps): bump axios", "", ["security"]),
        {},
    ),
    ("read_manifest", {"id": "a1"}, "manifest", ("a1",), {}),
    (
        "write_manifest",
        {"id": "a1", "content": "[project]\n"},
        "write_manifest",
        ("a1", "[project]\n"),
        {},
    ),
    (
        "set_cloud",
        {"id": "a1", "target": "docker"},
        "set_cloud",
        ("a1", "docker", None),
        {},
    ),
    (
        "add_service",
        {"id": "a1", "name": "postgres", "provider": "docker", "source": "acme"},
        "add_service",
        ("a1", "postgres", "docker", "acme"),
        {},
    ),
    (
        "commit_changes",
        {"id": "a1", "message": "chore: x"},
        "commit",
        ("a1", "chore: x", True, None, False),
        {},
    ),
    (
        "commit_changes",
        {
            "id": "a1",
            "message": "chore: x",
            "branch_kind": "chore",
            "branch_code": "7",
            "pull_request": True,
        },
        "commit",
        ("a1", "chore: x", True, {"kind": "chore", "code": "7", "slug": None}, True),
        {},
    ),
    ("list_matrix", {}, "matrix", (), {}),
    (
        "template_prompt",
        {"type": "web", "template": "fastapi", "stack": "python"},
        "template_prompt",
        ("web", "fastapi", "python"),
        {},
    ),
    (
        "deployments_create",
        {"id": "a1", "stage": "prod", "dry_run": False, "background": True},
        "deploy_later",
        ("a1", "prod", None),
        {"reason": None, "skip_gates": ()},
    ),
    (
        "deployments_create",
        {"id": "a1", "stage": "prod", "background": True},
        "deploy",
        ("a1", "prod", True, None),
        {"reason": None, "skip_gates": ()},
    ),
    ("scopes_list", {"id": "a1"}, "scopes", ("p1", "d1", None), {}),
    (
        "deployments_list",
        {"id": "a1"},
        "deployments",
        ("p1", "d1"),
        {"limit": 10, "stage": None, "target": None},
    ),
    (
        "deployments_record",
        {"id": "a1", "target": "web", "version": "1.3.0"},
        "record_deployment",
        ("p1", "d1", "web", "1.3.0", None, None, None, True),
        {},
    ),
    (
        "create_scope",
        {"id": "a1", "name": "staging"},
        "create_scope",
        (
            "p1",
            "d1",
            {"name": "staging", "criticality": "low"},
            None,
        ),
        {},
    ),
    (
        "update_scope",
        {"id": "a1", "name": "prod", "criticality": "critical"},
        "update_scope",
        (
            "p1",
            "d1",
            "prod",
            {"name": "prod", "kind": "web", "criticality": "critical"},
            None,
        ),
        {},
    ),
    (
        "delete_scope",
        {"id": "a1", "name": "prod"},
        "delete_scope",
        ("p1", "d1", "prod", None),
        {},
    ),
    (
        "scopes_create",
        {"id": "a1", "name": "staging"},
        "create_scope",
        (
            "p1",
            "d1",
            {"name": "staging", "criticality": "low"},
            None,
        ),
        {},
    ),
    (
        "scopes_update",
        {"id": "a1", "name": "prod", "criticality": "critical"},
        "update_scope",
        (
            "p1",
            "d1",
            "prod",
            {"name": "prod", "kind": "web", "criticality": "critical"},
            None,
        ),
        {},
    ),
    (
        "scopes_delete",
        {"id": "a1", "name": "prod"},
        "delete_scope",
        ("p1", "d1", "prod", None),
        {},
    ),
    (
        "scopes_get",
        {"id": "a1", "name": "prod"},
        "scopes",
        ("p1", "d1", None),
        {},
    ),
    (
        "releases_readiness",
        {"id": "a1", "tag": "1.2.3"},
        "readiness",
        ("p1", "d1", "v1.2.3", None),
        {},
    ),
    (
        "release_readiness",
        {"id": "a1", "tag": "1.2.3"},
        "readiness",
        ("p1", "d1", "v1.2.3", None),
        {},
    ),
    (
        "recheck_readiness",
        {"id": "a1", "tag": "web/v1.2.3", "scope": "prod"},
        "check_readiness",
        ("p1", "d1", "web/v1.2.3", "prod", None),
        {},
    ),
    ("job_status", {"job_id": "j1"}, "job", ("j1",), {}),
    ("job_logs", {"job_id": "j1", "after": 5}, "job_logs", ("j1",), {"after": 5}),
    ("job_status", {"id": "j1"}, "job", ("j1",), {}),
    ("job_logs", {"id": "j1", "after": 5}, "job_logs", ("j1",), {"after": 5}),
    ("get_app_ci", {"id": "a1"}, "app_ci", ("p1", "d1", None, None), {}),
    (
        "get_app_ci",
        {"id": "a1", "sync": True, "source": "jenkins"},
        "sync_app_ci",
        ("p1", "d1", None, "jenkins"),
        {},
    ),
    (
        "set_app_ci",
        {"id": "a1", "ci_host": "c1", "job": "team/app"},
        "link_app_ci",
        ("p1", "d1", "c1", "team/app", None),
        {},
    ),
    ("run_ci", {"id": "a1", "ref": "main"}, "run_ci", ("p1", "d1", "main", None), {}),
    (
        "pipelines_cancel",
        {"id": "a1", "number": 7, "job": "ci.yml"},
        "cancel_ci_run",
        ("p1", "d1", 7, "ci.yml", None),
        {},
    ),
    (
        "pipelines_retry",
        {"id": "a1", "number": 7},
        "retry_ci_run",
        ("p1", "d1", 7, "", None),
        {},
    ),
    (
        "pipelines_checks",
        {"id": "a1", "ref": "7"},
        "ci_checks",
        ("p1", "d1", "7", None),
        {},
    ),
    (
        "get_ci_checks",
        {"id": "a1", "ref": "7"},
        "ci_checks",
        ("p1", "d1", "7", None),
        {},
    ),
    (
        "get_ci_run_log",
        {"id": "a1", "number": 7, "job": "app", "start": 10, "node": "build"},
        "ci_log",
        ("p1", "d1", 7, "app", 10, "build", None, False, None),
        {},
    ),
    (
        "get_ci_run_log",
        {"id": "a1", "number": 7, "job": "app", "tail": True, "limit": 4096},
        "ci_log",
        ("p1", "d1", 7, "app", 0, None, None, True, 4096),
        {},
    ),
    (
        "get_ci_run",
        {"id": "a1", "number": 7, "job": "app"},
        "ci_run",
        ("p1", "d1", 7, "app", None),
        {},
    ),
    ("get_ci_queue", {"id": "a1"}, "ci_queue", ("p1", "d1", None), {}),
    (
        "ci_fix_prompt",
        {"id": "a1", "number": 7, "job": "app"},
        "ci_fix_prompt",
        ("p1", "d1", 7, "app", None),
        {},
    ),
    ("list_ci_hosts", {}, "ci_hosts", (None,), {}),
    ("test_ci_host", {"id": "c1"}, "test_ci_host", ("c1", None), {}),
    (
        "test_connection",
        {"plugin": "dokploy", "organization": "acme"},
        "test_connection",
        ("dokploy", "acme"),
        {},
    ),
    ("list_hosts", {"organization": "acme"}, "hosts", ("acme",), {}),
    (
        "protection_default",
        {"organization": "acme"},
        "protection_default",
        ("acme",),
        {},
    ),
    (
        "set_protection_default",
        {"enforce": True},
        "set_protection_default",
        (True, None),
        {},
    ),
    (
        "preview_install",
        {"project": "shop"},
        "preview_install",
        ("p1", {"apps": []}, None),
        {},
    ),
    (
        "preview_install",
        {
            "project": "shop",
            "apps": ["a1"],
            "type": "library",
            "ci": "gitlab",
            "language": "python",
        },
        "preview_install",
        (
            "p1",
            {"apps": ["d1"], "type": "library", "ci": "gitlab", "language": "python"},
            None,
        ),
        {},
    ),
    (
        "preview_install",
        {"project": "p1", "overrides": {"a1": {"type": "worker", "ci": "none"}}},
        "preview_install",
        (
            "p1",
            {
                "apps": [{"app_id": "d1", "type": "worker", "ci": "none"}],
            },
            None,
        ),
        {},
    ),
    ("install_plan", {"project": "shop"}, "install_plan", ("p1", None, None), {}),
    (
        "suggest_adoption",
        {"id": "a1"},
        "start_ai_task",
        ("p1", "d1", "adoption", {}, None),
        {},
    ),
    (
        "suggest_adoption",
        {"id": "a1", "job": "j9"},
        "ai_task_job",
        ("p1", "d1", "j9", None),
        {},
    ),
    (
        "install_plan",
        {"project": "shop", "job": "j1", "organization": "acme"},
        "install_plan",
        ("p1", "j1", "acme"),
        {},
    ),
    (
        "set_app_host",
        {"id": "a1", "host": "h1"},
        "set_app_host",
        ("p1", "d1", "h1", None),
        {},
    ),
    (
        "list_import_organizations",
        {"host": "h1"},
        "import_organizations",
        ("h1", None),
        {},
    ),
    (
        "preview_organization_import",
        {"host": "h1", "login": "acme"},
        "import_preview",
        ("h1", "acme", None),
        {},
    ),
    (
        "import_organization",
        {"host": "h1", "login": "acme", "repositories": ["acme/web"]},
        "import_organization",
        (
            {
                "host_id": "h1",
                "organization": "acme",
                "repositories": ["acme/web"],
                "teams": [],
                "people": [],
                "role": "developer",
                "roles": {},
                "people_roles": {},
                "project_id": None,
            },
            None,
        ),
        {},
    ),
]


@unittest.skipUnless(HAS_MCP, "mcp is not installed")
class RemoteToolsTest(TempCase):
    def setUp(self):
        super().setUp()
        from action_platform.mcp.server import REMOTE_INSTRUCTIONS, MCPServer
        from action_platform.mcp.tools import flow, remote as remote_tools

        self.fake = FakeRemote()
        self.fake.projects_rows = [
            {
                "id": "p1",
                "name": "Shop",
                "slug": "shop",
                "apps": [{"id": "d1", "registry_id": "a1", "name": "orders"}],
            }
        ]
        self.server = MCPServer("action-platform", instructions=REMOTE_INSTRUCTIONS)
        remote_tools.register(self.server, self.fake, admin=True)
        flow.register_rules(self.server)

    def call(self, tool: str, args: dict[str, Any]):
        result = asyncio.run(self.server.call_tool(tool, args))

        if result.structured_content:
            return result.structured_content.get("result", result.structured_content)

        return json.loads(result.content[0].text)

    def test_every_tool_calls_the_client(self):
        for tool, args, method, expected_args, expected_kwargs in CASES:
            with self.subTest(tool=tool, args=args):
                self.fake.calls.clear()
                self.call(tool, args)
                self.assertIn((method, expected_args, expected_kwargs), self.fake.calls)

    def test_write_manifest_writes_the_file_into_the_clone(self):
        result = self.call("write_manifest", {"id": "a1", "content": "[project]\n"})

        self.assertEqual(
            [c[0] for c in self.fake.calls], ["write_manifest", "export_manifest"]
        )
        self.assertTrue(result["mirrored"])

    def test_a_queued_operation_answers_without_a_job_id(self):
        for tool, args in (
            (
                "deployments_create",
                {"id": "a1", "stage": "prod", "dry_run": False, "background": True},
            ),
            (
                "deployments_rollback",
                {
                    "id": "a1",
                    "target": "web",
                    "stage": "prod",
                    "version": "1.0.0",
                    "dry_run": False,
                    "background": True,
                },
            ),
        ):
            with self.subTest(tool=tool):
                answer = self.call(tool, args)

                self.assertEqual(answer["status"], "queued")
                self.assertNotIn("job", answer)
                self.assertNotIn("poll", answer)
                self.assertIn("deployments_status", answer["message"])

    def test_recheck_waits_and_answers_the_readiness(self):
        self.fake.readiness_rows = []
        answer = self.call(
            "releases_recheck", {"id": "a1", "tag": "web/v1.2.3", "scope": "prod"}
        )

        self.assertEqual(answer, [])
        self.assertEqual(
            [
                name
                for name, *_ in self.fake.calls
                if name in ("check_readiness", "wait_job", "readiness")
            ],
            ["check_readiness", "wait_job", "readiness"],
        )

    def test_preview_waits_and_answers_the_plan(self):
        answer = self.call("projects_preview", {"project": "shop"})

        self.assertEqual(answer["apps"], [])
        self.assertEqual(self.fake.calls[-1][0], "install_plan")

    def test_import_waits_and_answers_what_it_did(self):
        answer = self.call(
            "organizations_import",
            {"host": "h1", "login": "acme", "repositories": ["acme/api"]},
        )

        self.assertEqual(answer, {})
        self.assertIn("wait_job", [name for name, *_ in self.fake.calls])

    def test_scan_waits_and_answers_the_vulnerabilities(self):
        self.call("security_scan", {"project": "shop"})

        self.assertEqual(
            [
                name
                for name, *_ in self.fake.calls
                if name in ("scan_project_security", "wait_job", "project_security")
            ],
            ["scan_project_security", "wait_job", "project_security"],
        )

    def test_fix_with_ai_for_ci_names_the_run_and_the_app_exists(self):
        for args, wanted in (
            (
                {"project": "shop", "app": "orders", "kind": "ci"},
                "names the failed run",
            ),
            ({"project": "shop", "app": "nope", "kind": "security"}, "apps_list"),
            (
                {
                    "project": "shop",
                    "app": "orders",
                    "kind": "ci",
                    "run": 3,
                    "pull_request": 77,
                },
                "applies to kind=security",
            ),
        ):
            with self.subTest(args=args):
                with self.assertRaises(ToolError) as caught:
                    asyncio.run(self.server.call_tool("fix_with_ai", args))

                self.assertIn(wanted, str(caught.exception))

    def test_apply_overlay_refuses_what_the_run_could_not_do(self):
        for args, wanted in (
            (
                {"project": "shop", "app": "orders", "mode": "manual", "release": True},
                "automatic flow",
            ),
            ({"project": "shop", "app": "orders", "scope": "prod"}, "release=true"),
            ({"project": "shop", "app": "nope"}, "apps_list"),
        ):
            with self.subTest(args=args):
                with self.assertRaises(ToolError) as caught:
                    asyncio.run(self.server.call_tool("apply_overlay", args))

                self.assertIn(wanted, str(caught.exception))

    def test_ci_run_log_without_a_number_reads_the_latest_failed_run(self):
        log = self.call("get_ci_run_log", {"id": "a1"})

        self.assertEqual(log["text"], "boom")
        self.assertEqual(
            [c[0] for c in self.fake.calls[-2:]], ["ci_pipelines", "ci_log"]
        )
        self.assertEqual(
            self.fake.calls[-2][1:], (("p1", "d1", None, "failure", 1, None), {})
        )
        self.assertEqual(
            self.fake.calls[-1][1], ("p1", "d1", 9, "app", 0, None, None, False, None)
        )

    def test_ci_fix_prompt_without_a_number_is_the_latest_failed_run(self):
        text = self.call("ci_fix_prompt", {"id": "a1"})

        self.assertIn("Fix the failed CI run", text)
        self.assertEqual(
            [c[0] for c in self.fake.calls[-2:]], ["ci_pipelines", "ci_fix_prompt"]
        )
        self.assertEqual(self.fake.calls[-1][1], ("p1", "d1", 9, "app", None))

        self.fake.pipelines_empty = True

        with self.assertRaises(Exception) as caught:
            self.call("ci_fix_prompt", {"id": "a1"})

        self.assertIn("no failed run", str(caught.exception))

    def test_ci_run_without_a_number_reads_the_latest_run(self):
        found = self.call("get_ci_run", {"id": "a1"})

        self.assertEqual(found["waiting"], "Waiting for next available executor")
        self.assertEqual(
            [c[0] for c in self.fake.calls[-2:]], ["ci_pipelines", "ci_run"]
        )
        self.assertEqual(
            self.fake.calls[-2][1:], (("p1", "d1", None, None, 1, None), {})
        )
        self.assertEqual(self.fake.calls[-1][1], ("p1", "d1", 9, "app", None))

        self.fake.pipelines_empty = True

        with self.assertRaises(Exception) as caught:
            self.call("get_ci_run", {"id": "a1"})

        self.assertIn("no run to read", str(caught.exception))

    def test_ci_queue_answers_the_apps_ci_server_queue_and_executors(self):
        found = self.call("get_ci_queue", {"id": "a1"})

        self.assertEqual(
            [(e["node"], e["busy"]) for e in found["executors"]], [("built-in", False)]
        )
        self.assertEqual(self.fake.calls[-1][0], "ci_queue")

    def test_ci_run_log_without_a_failed_run_says_so(self):
        self.fake.pipelines_empty = True

        with self.assertRaises(Exception) as caught:
            self.call("get_ci_run_log", {"id": "a1"})

        self.assertIn("no failed run", str(caught.exception))

    def test_whoami_reports_account_role_scope_and_permissions(self):
        who = self.call("whoami", {})

        self.assertEqual(who["server"], "https://p.example")
        self.assertEqual(who["user"]["email"], "me@example.com")
        self.assertEqual(who["organization"]["name"], "Acme")
        self.assertEqual(who["role"], "Member")
        self.assertEqual(
            who["teams"],
            [
                {
                    "id": "t1",
                    "name": "Core",
                    "role": "deployer",
                    "role_label": "Deployer",
                }
            ],
        )
        self.assertEqual(who["scope"], ["read", "write"])
        self.assertFalse(who["can"]["app.release"])
        self.assertTrue(who["can"]["app.configure"])
        self.assertEqual(who["client_version"], __version__)
        self.assertEqual(who["min_client_version"], "999.0.0")
        self.assertIn("uvx --refresh", who["upgrade"])

    def test_directory_tools_call_the_platform(self):
        for tool, method in (
            ("list_organizations", "organizations"),
            ("list_projects", "projects"),
            ("list_teams", "teams"),
            ("list_members", "members"),
        ):
            with self.subTest(tool=tool):
                self.call(tool, {})
                self.assertEqual(self.fake.calls[-1][0], method)

    def test_management_tools_send_their_arguments(self):
        for tool, args, expected in (
            (
                "create_project",
                {"name": "Shop"},
                (
                    "create_project",
                    ("Shop", ""),
                    {"organization": None, "team_id": None},
                ),
            ),
            (
                "create_project",
                {"name": "Shop", "team_id": "t1"},
                (
                    "create_project",
                    ("Shop", ""),
                    {"organization": None, "team_id": "t1"},
                ),
            ),
            (
                "create_team",
                {"name": "Core", "description": "d", "organization": "acme"},
                ("create_team", ("Core", "d"), {"organization": "acme"}),
            ),
            (
                "teams_delete",
                {"team_id": "t1", "organization": "acme"},
                ("delete_team", ("t1",), {"organization": "acme"}),
            ),
            (
                "add_team_member",
                {"team_id": "t1", "user_id": "u1"},
                ("add_team_member", ("t1", "u1", "developer"), {"organization": None}),
            ),
            (
                "add_team_member",
                {"team_id": "t1", "user_id": "u1", "role": "maintainer"},
                ("add_team_member", ("t1", "u1", "maintainer"), {"organization": None}),
            ),
            (
                "set_team_member_role",
                {"team_id": "t1", "user_id": "u1", "role": "viewer"},
                (
                    "set_team_member_role",
                    ("t1", "u1", "viewer"),
                    {"organization": None},
                ),
            ),
            (
                "assign_project_team",
                {"project_id": "p1", "team_id": "t1"},
                ("assign_project_team", ("p1", "t1"), {"organization": None}),
            ),
            (
                "assign_project_team",
                {"project_id": "p1"},
                ("assign_project_team", ("p1", None), {"organization": None}),
            ),
            (
                "set_member_role",
                {"user_id": "u1", "role": "admin"},
                ("set_member_role", ("u1", "admin"), {"organization": None}),
            ),
            (
                "remove_member",
                {"user_id": "u1", "organization": "acme"},
                ("remove_member", ("u1",), {"organization": "acme"}),
            ),
            (
                "leave_organization",
                {"organization": "acme"},
                ("leave_organization", (), {"organization": "acme"}),
            ),
            (
                "remove_team_member",
                {"team_id": "t1", "user_id": "u1"},
                ("remove_team_member", ("t1", "u1"), {"organization": None}),
            ),
            ("list_invitations", {}, ("invitations", (None,), {})),
            (
                "invite_member",
                {
                    "email": "b@x.io",
                    "role": "member",
                    "teams": [{"team_id": "t1", "role": "viewer"}],
                },
                (
                    "invite",
                    ("b@x.io", "member", None, [{"team_id": "t1", "role": "viewer"}]),
                    {},
                ),
            ),
            (
                "invite_member",
                {"email": "b@x.io", "role": "admin"},
                ("invite", ("b@x.io", "admin", None, []), {}),
            ),
            (
                "cancel_invitation",
                {"id": "i1"},
                ("cancel_invitation", ("i1", None), {}),
            ),
        ):
            with self.subTest(tool=tool):
                self.call(tool, args)
                self.assertEqual(self.fake.calls[-1], expected)

    def test_an_invitation_answers_with_the_link_that_accepts_it(self):
        sent = self.call("invite_member", {"email": "b@x.io", "role": "member"})

        self.assertEqual(sent["link"], "https://p.example/invite/i1")

    def test_update_team_keeps_what_is_left_out(self):
        self.fake.team_rows = [
            {"id": "t1", "name": "Core", "slug": "core", "description": "Old"}
        ]

        self.call("teams_update", {"team_id": "t1", "name": "Platform"})
        self.call("teams_update", {"team_id": "t1", "description": "New"})

        self.assertEqual(
            [c for c in self.fake.calls if c[0] == "update_team"],
            [
                ("update_team", ("t1", "Platform", "Old"), {"organization": None}),
                ("update_team", ("t1", "Core", "New"), {"organization": None}),
            ],
        )

    def test_update_team_names_a_team_it_does_not_find(self):
        with self.assertRaises(Exception) as caught:
            self.call("teams_update", {"team_id": "nope", "name": "X"})

        self.assertIn("teams_list", str(caught.exception))

    def test_a_team_role_is_not_an_organization_role(self):
        for tool, args in (
            ("invite_member", {"email": "b@x.io", "role": "viewer"}),
            ("set_member_role", {"user_id": "u1", "role": "deployer"}),
            ("add_team_member", {"team_id": "t1", "user_id": "u1", "role": "admin"}),
            (
                "set_team_member_role",
                {"team_id": "t1", "user_id": "u1", "role": "owner"},
            ),
            (
                "invite_member",
                {
                    "email": "b@x.io",
                    "role": "member",
                    "teams": [{"team_id": "t1", "role": "admin"}],
                },
            ),
        ):
            with self.subTest(tool=tool, args=args), self.assertRaises(ToolError):
                asyncio.run(self.server.call_tool(tool, args))

        self.assertEqual(self.fake.calls, [])

    def test_add_ci_host_reads_the_token_from_the_named_variable(self):
        self.setenv("ACME_JENKINS_TOKEN", "tok-1")

        self.call(
            "add_ci_host",
            {"base_url": "https://ci.example.com", "token_env": "ACME_JENKINS_TOKEN"},
        )

        self.assertEqual(
            self.fake.calls[-1],
            (
                "add_ci_host",
                ("jenkins", "https://ci.example.com", "tok-1", "", "", None),
                {},
            ),
        )

    def test_add_ci_host_refuses_a_missing_variable_or_a_token_as_its_name(self):
        for name in ("NOT_SET_ANYWHERE", "tok-1 with spaces"):
            with self.subTest(name=name), self.assertRaises(ToolError):
                asyncio.run(
                    self.server.call_tool(
                        "add_ci_host",
                        {"base_url": "https://ci.example.com", "token_env": name},
                    )
                )

        self.assertNotIn("add_ci_host", [c[0] for c in self.fake.calls])

    def shipped(self, *rows: tuple[str, str, str, str]) -> None:
        self.fake.deployments_rows = [
            {
                "id": f"r{n}",
                "target": target,
                "kind": "aws/lambda",
                "stage": "prod",
                "version": version,
                "status": status,
                "executor": "platform",
                "finished_at": when,
            }
            for n, (target, version, status, when) in enumerate(rows)
        ]

    def test_rollback_defaults_to_the_release_the_target_ran_before(self):
        self.shipped(
            ("lambda", "1.2.0", "verified", "2026-11-01T10:00:00"),
            ("lambda", "1.3.0", "success", "2026-11-01T11:00:00"),
            ("site", "1.3.5", "verified", "2026-11-01T11:30:00"),
            ("lambda", "1.4.0", "verified", "2026-11-01T12:00:00"),
            ("lambda", "1.5.0", "failure", "2026-11-01T13:00:00"),
        )

        self.call(
            "deployments_rollback", {"id": "a1", "target": "lambda", "stage": "prod"}
        )

        self.assertEqual(
            self.fake.calls[-1],
            (
                "deploy",
                ("a1", "prod", True, "v1.3.0"),
                {"target": "lambda", "reason": None},
            ),
        )

    def test_rollback_without_an_earlier_release_says_so(self):
        self.shipped(("lambda", "1.4.0", "verified", "2026-11-01T12:00:00"))

        with self.assertRaises(ToolError) as caught:
            asyncio.run(
                self.server.call_tool(
                    "deployments_rollback",
                    {"id": "a1", "target": "lambda", "stage": "prod"},
                )
            )

        self.assertIn("no earlier successful release", str(caught.exception))
        self.assertNotIn("deploy", [c[0] for c in self.fake.calls])

    def test_preview_install_refuses_an_app_of_another_project(self):
        with self.assertRaises(ToolError) as caught:
            asyncio.run(
                self.server.call_tool(
                    "preview_install",
                    {"project": "shop", "overrides": {"nope": {"type": "web"}}},
                )
            )

        self.assertIn("nope", str(caught.exception))
        self.assertNotIn("preview_install", [c[0] for c in self.fake.calls])

    def test_scopes_update_refuses_an_unknown_scope(self):
        for tool in ("scopes_update", "update_scope"):
            with self.subTest(tool=tool):
                with self.assertRaises(ToolError) as caught:
                    asyncio.run(
                        self.server.call_tool(tool, {"id": "a1", "name": "nope"})
                    )

                self.assertIn("scopes_list", str(caught.exception))

    def test_scopes_get_refuses_an_unknown_scope(self):
        with self.assertRaises(ToolError) as caught:
            asyncio.run(
                self.server.call_tool("scopes_get", {"id": "a1", "name": "nope"})
            )

        self.assertIn("scopes_list", str(caught.exception))

    def test_release_readiness_keeps_the_scope_asked_for(self):
        self.fake.readiness_rows = [
            {"stage": "dev", "status": "done", "verdict": "ok"},
            {"stage": "prod", "status": "done", "verdict": "blocked"},
        ]

        rows = self.call(
            "releases_readiness", {"id": "a1", "tag": "v1", "scope": "prod"}
        )

        self.assertEqual([r["stage"] for r in rows], ["prod"])

    def test_deploy_app_checks_readiness_before_the_dry_run(self):
        from action_platform.mcp import prompts

        prompts.register_remote(self.server)
        result = asyncio.run(self.server.get_prompt("deploy_app", {}))
        text = "\n".join(m.content.text for m in result.messages)

        self.assertLess(text.index("releases_readiness"), text.index("dry_run=true"))
        self.assertLess(text.index("wait for a yes"), text.index("dry_run=false"))
        self.assertIn("deployments_logs", text)
        self.assertIn("deployments_wait", text)

    def test_adopt_organization_previews_before_importing(self):
        from action_platform.mcp import prompts

        prompts.register_remote(self.server)
        result = asyncio.run(self.server.get_prompt("adopt_organization", {}))
        text = "\n".join(m.content.text for m in result.messages)

        self.assertLess(
            text.index("organizations_preview"),
            text.index("wait for a yes"),
        )
        self.assertLess(
            text.index("wait for a yes"), text.index("Call organizations_import")
        )

    def test_push_branch_bundles_the_new_commits_of_the_checkout(self):
        import subprocess
        import tempfile
        from pathlib import Path

        repo = repo_with_origin(self.tmp_path, files={}, message="chore: bootstrap")
        git(repo, "checkout", "-qb", "bugfix/9-lockfile")
        git(repo, "commit", "-q", "--allow-empty", "-m", "fix(deps): relock")

        answer = self.call(
            "push_branch",
            {"id": "a1", "project": str(repo), "pull_request": True, "body": "b"},
        )

        name, args, kwargs = self.fake.calls[-1]
        self.assertEqual(
            (name, args[0], args[1]), ("push_branch", "a1", "bugfix/9-lockfile")
        )
        self.assertEqual(
            kwargs,
            {"pull_request": True, "title": None, "body": "b", "draft": False},
        )
        self.assertEqual(answer["pull_request"]["number"], 3)

        with tempfile.TemporaryDirectory() as tmp:
            bundle = Path(tmp) / "b.bundle"
            bundle.write_bytes(args[2])
            heads = subprocess.run(
                ["git", "bundle", "list-heads", str(bundle)],
                capture_output=True,
                encoding="utf-8",
                check=True,
            ).stdout

        self.assertIn("refs/heads/bugfix/9-lockfile", heads)

    def test_push_branch_refuses_a_branch_that_fails_the_audit(self):
        repo = repo_with_origin(self.tmp_path, files={}, message="chore: bootstrap")
        git(repo, "checkout", "-qb", "bugfix/9-lockfile")
        git(repo, "commit", "-q", "--allow-empty", "-m", "wip")

        with self.assertRaises((ToolError, UnexpectedToolError)):
            asyncio.run(
                self.server.call_tool("push_branch", {"id": "a1", "project": str(repo)})
            )

        self.assertNotIn("push_branch", [c[0] for c in self.fake.calls])

    def test_branches_audit_says_it_checked_the_platform_clone(self):
        answer = self.call("branches_audit", {"id": "a1"})

        self.assertIn("platform's clone", answer["checked"])
        self.assertIn("project", answer["checked"])

    def test_branches_audit_checks_the_commits_of_a_local_checkout(self):
        repo = repo_with_origin(self.tmp_path, files={}, message="chore: bootstrap")
        git(repo, "checkout", "-qb", "bugfix/9-lockfile")
        git(repo, "commit", "-q", "--allow-empty", "-m", "fix(deps): relock")
        git(repo, "commit", "-q", "--allow-empty", "-m", "wip")
        calls = len(self.fake.calls)

        answer = self.call("branches_audit", {"id": "a1", "project": str(repo)})

        self.assertEqual(answer["branch"], "bugfix/9-lockfile")
        self.assertEqual(answer["checked_commits"], 2)
        self.assertFalse(answer["ok"])
        self.assertIn("local checkout", answer["checked"])
        self.assertEqual(len(self.fake.calls), calls)

    def test_current_context_matches_the_checkout_to_an_app(self):
        repo = repo_with_origin(self.tmp_path)
        git(repo, "remote", "set-url", "origin", "git@github.com:Acme/Orders.git")
        self.fake.apps_rows = [
            {"id": "r1", "name": "orders", "url": "https://github.com/acme/orders"}
        ]
        self.fake.projects_rows = [
            {
                "id": "p1",
                "name": "Shop",
                "slug": "shop",
                "team": None,
                "apps": [{"id": "d1", "registry_id": "r1", "name": "orders"}],
            }
        ]

        context = self.call("current_context", {"project": str(repo)})

        self.assertEqual(context["app"]["id"], "r1")
        self.assertEqual(context["project"]["name"], "Shop")
        self.assertEqual(context["organization"]["name"], "Acme")
        self.assertIsNone(context["hint"])

        elsewhere = self.tmp_path / "plain"
        elsewhere.mkdir()
        self.assertIn(
            "not an app",
            self.call("current_context", {"project": str(elsewhere)})["hint"],
        )

    def test_init_app_picks_the_host_whose_default_owner_is_the_owner(self):
        second = {
            **self.fake.hosts_rows[0],
            "id": "h2",
            "name": "GitHub · play",
            "default_owner": "play",
        }
        self.fake.hosts_rows.append(second)

        self.call(
            "init_app",
            {"project": "shop", "type": "web", "name": "Orders", "owner": "play"},
        )

        self.assertEqual(self.fake.calls[-1][1][1]["source_host_id"], "h2")

    def test_init_app_names_the_hosts_when_it_cannot_choose(self):
        second = {
            **self.fake.hosts_rows[0],
            "id": "h2",
            "name": "GitHub · play",
            "default_owner": "play",
        }
        self.fake.hosts_rows.append(second)

        with self.assertRaises(Exception) as caught:
            self.call("init_app", {"project": "shop", "type": "web", "name": "Orders"})

        self.assertIn("h2", str(caught.exception))

    def test_init_app_picks_the_only_host_of_the_ci_kind(self):
        gitlab = {
            **self.fake.hosts_rows[0],
            "id": "h2",
            "kind": "gitlab",
            "name": "GitLab · me",
            "default_owner": "me",
        }
        self.fake.hosts_rows.append(gitlab)

        for ci, expected in (("github", "h1"), ("gitlab", "h2")):
            with self.subTest(ci=ci):
                self.call(
                    "init_app",
                    {
                        "project": "shop",
                        "type": "web",
                        "name": "Orders",
                        "owner": "playground",
                        "ci": ci,
                    },
                )

                self.assertEqual(self.fake.calls[-1][1][1]["source_host_id"], expected)

    def test_init_app_takes_the_host_by_name(self):
        second = {
            **self.fake.hosts_rows[0],
            "id": "h2",
            "name": "GitHub · play",
            "default_owner": "play",
        }
        self.fake.hosts_rows.append(second)

        self.call(
            "init_app",
            {
                "project": "shop",
                "type": "web",
                "name": "Orders",
                "host": "GitHub · play",
            },
        )

        self.assertEqual(self.fake.calls[-1][1][1]["source_host_id"], "h2")

    def test_init_app_sends_the_whole_request(self):
        self.call(
            "init_app",
            {
                "project": "shop",
                "type": "web",
                "name": "Orders",
                "stack": "python",
                "cloud": "docker",
                "source": "acme",
                "push": True,
                "private": True,
            },
        )

        name, args, _ = self.fake.calls[-1]
        self.assertEqual(name, "init")
        self.assertEqual(args[0], "p1")
        self.assertEqual(
            args[1],
            {
                "source_host_id": "h1",
                "type": "web",
                "stack": "python",
                "template": None,
                "name": "Orders",
                "ci": "github",
                "cloud": "docker",
                "template_source": "acme",
                "github_owner": None,
                "push": True,
                "private": True,
                "license": "none",
            },
        )

    def test_unknown_project_or_app_is_a_readable_error(self):
        for tool, args in (
            ("add_app", {"project": "nope", "url": "https://x/y.git"}),
            ("remove_app", {"id": "zz"}),
        ):
            with self.subTest(tool=tool):
                with self.assertRaises(ToolError) as caught:
                    asyncio.run(self.server.call_tool(tool, args))

                self.assertIn("_list", str(caught.exception))
                self.assertNotIsInstance(caught.exception, UnexpectedToolError)

    def test_project_tools_name_the_organization_of_the_row(self):
        self.fake.projects_rows[0]["organization"] = {"id": "o2", "name": "Other"}

        for tool, args, expected in (
            (
                "add_app",
                {"project": "shop", "url": "https://x/y.git"},
                ("add_app", ("p1", "https://x/y.git", None, "o2"), {}),
            ),
            (
                "remove_app",
                {"id": "a1", "dry_run": False},
                ("remove_app", ("p1", "d1", False, "o2"), {}),
            ),
            (
                "delete_project",
                {"project": "p1"},
                ("delete_project", ("p1", False, "o2"), {}),
            ),
        ):
            with self.subTest(tool=tool):
                self.call(tool, args)
                self.assertEqual(self.fake.calls[-1], expected)

    def test_remove_app_answers_with_what_the_platform_removed(self):
        self.assertEqual(
            self.call("remove_app", {"id": "a1", "dry_run": False}),
            {"removed": ["d1"], "repositories": []},
        )

    def test_remove_app_dry_run_lists_what_is_lost_and_warns(self):
        found = self.call("remove_app", {"id": "a1"})

        self.assertEqual(found["lost"], ["2 scopes", "3 deployments", "the CI link"])
        self.assertIn("installing the platform", found["warnings"][0])
        self.assertNotIn("remove_app", [c[0] for c in self.fake.calls])

    def test_move_app_dry_run_shows_what_moves(self):
        found = self.call("move_app", {"id": "a1", "project": "ops"})

        self.assertTrue(found["dry_run"])
        self.assertEqual(found["apps"][0]["to_project"]["slug"], "ops")

    def test_move_app_needs_an_app(self):
        with self.assertRaises(ToolError) as caught:
            asyncio.run(self.server.call_tool("move_app", {"project": "ops"}))

        self.assertIn("apps_list", str(caught.exception))

    def test_remote_surface_excludes_local_only_tools(self):
        names = {t.name for t in asyncio.run(self.server.list_tools())}

        self.assertLessEqual(
            {
                "whoami",
                "list_apps",
                "add_app",
                "sync_app",
                "releases_create",
                "release",
                "deployments_create",
                "gitflow_rules",
                "commit_changes",
            },
            names,
        )
        self.assertNotIn("init_project", names)
        self.assertNotIn("install_hooks", names)


CONCERNS = {
    "protection": {
        "protection_status",
        "branches_protection",
        "apply_protection",
        "branches_protect",
        "protection_default",
        "set_protection_default",
    },
    "connections": {"connection_fix_prompt", "test_connection"},
    "security": {
        "project_security",
        "security_list",
        "scan_project_security",
        "security_scan",
        "security_fix_prompt",
        "security_fix",
        "security_prompt",
        "open_security_fix_pr",
        "security_open",
    },
    "metrics": {"metrics_delivery", "insights", "metrics_query"},
    "observe": {"logs_query", "logs_tail", "traces_list", "alerts_list"},
    "freezes": {"list_freezes", "deployments_freezes"},
    "hub": {"hub_search", "hub_publish", "hub_install"},
    "feedback": {"feedback_send"},
    "agents": {
        "agent_sessions_list",
        "agent_sessions_get",
        "agent_sessions_create",
        "agent_sessions_update",
        "agent_sessions_close",
        "agent_sessions_events",
        "agent_sessions_record",
        "agent_sessions_visibility",
        "agent_sessions_limit",
    },
    "events": {"events_poll"},
    "live": {"live_status"},
    "notes": {
        "context_list",
        "context_search",
        "context_get",
        "context_create",
        "context_update",
        "context_delete",
        "context_add",
        "context_edit",
        "context_remove",
        "context_proposals",
        "context_save",
        "context_discard",
    },
    "approvals": {
        "list_approvals",
        "deployments_approvals",
        "decide_approval",
        "deployments_decide",
    },
    "ai_fix": {
        "fix_with_ai",
        "pull_requests_fix",
        "ai_fix_run",
        "pull_requests_status",
    },
    "change_runs": {"apply_overlay", "apps_apply", "change_run", "apps_change"},
    "directory": {
        "whoami",
        "organizations_whoami",
        "list_organizations",
        "organizations_list",
        "list_projects",
        "projects_list",
        "project_context_prompt",
        "projects_prompt",
        "list_teams",
        "teams_list",
        "list_members",
        "members_list",
        "create_project",
        "projects_create",
        "create_team",
        "teams_create",
        "teams_update",
        "teams_delete",
        "add_team_member",
        "teams_add",
        "teams_members_add",
        "set_team_member_role",
        "teams_role",
        "teams_members_update",
        "assign_project_team",
        "projects_assign",
        "projects_archive",
        "set_member_role",
        "members_role",
        "remove_member",
        "members_remove",
        "leave_organization",
        "organizations_leave",
        "remove_team_member",
        "teams_remove",
        "teams_members_remove",
        "list_invitations",
        "members_invitations",
        "members_invitations_list",
        "invite_member",
        "members_invite",
        "members_invitations_create",
        "cancel_invitation",
        "members_cancel",
        "members_invitations_delete",
    },
    "context": {"current_context", "apps_context"},
    "apps": {
        "list_apps",
        "apps_list",
        "add_app",
        "apps_add",
        "remove_app",
        "apps_remove",
        "move_app",
        "apps_move",
        "apps_archive",
        "delete_project",
        "projects_delete",
        "sync_app",
        "apps_sync",
        "app_info",
        "apps_get",
        "app_context_prompt",
        "apps_prompt",
        "init_app",
        "apps_init",
    },
    "flow": {
        "gitflow_audit",
        "branches_audit",
        "gitflow_fix_prompt",
        "branches_fix",
        "branches_prompt",
        "app_commits",
        "apps_commits",
        "app_branches",
        "branches_list",
        "branches_prune",
        "app_tags",
        "apps_tags",
        "releases_list",
        "app_releases",
        "releases_get",
        "releases_create",
        "release",
        "start_branch",
        "branches_start",
        "checkout_branch",
        "branches_checkout",
        "propose_pull_request",
        "pull_requests_propose",
        "open_pull_request",
        "pull_requests_open",
        "merge_pull_request",
        "pull_requests_merge",
        "sync_develop",
        "branches_sync",
        "create_issue",
        "branches_issue",
        "push_branch",
        "branches_push",
    },
    "configuration": {
        "read_manifest",
        "apps_manifest",
        "write_manifest",
        "apps_configure",
        "set_cloud",
        "apps_cloud",
        "add_service",
        "apps_service",
        "services_add",
        "commit_changes",
        "branches_commit",
    },
    "deploy": {
        "scopes_list",
        "list_scopes",
        "scopes_get",
        "scopes_create",
        "create_scope",
        "scopes_update",
        "update_scope",
        "scopes_delete",
        "delete_scope",
        "releases_readiness",
        "release_readiness",
        "readiness_fix_prompt",
        "releases_fix",
        "releases_prompt",
        "recheck_readiness",
        "releases_recheck",
        "deployments_create",
        "deploy",
        "deployments_rollback",
        "rollback",
        "diagnose",
        "apps_diagnose",
        "deployments_list",
        "list_deployments",
        "deployments_get",
        "deployments_status",
        "deployments_logs",
        "deployments_wait",
        "deployments_record",
        "record_deployment",
        "deploy_fix_prompt",
        "deployments_fix",
        "deployments_prompt",
        "rollback_prompt",
        "deployments_brief",
        "migrate_name",
        "deployments_migrate",
    },
    "jobs": {"job_status", "job_logs"},
    "ci": {
        "get_app_ci",
        "pipelines_link",
        "pipelines_logs",
        "get_ci_run_log",
        "pipelines_checks",
        "get_ci_checks",
        "pipelines_get",
        "get_ci_run",
        "pipelines_queue",
        "get_ci_queue",
        "pipelines_list",
        "pipelines_runs",
        "ci_fix_prompt",
        "pipelines_fix",
        "pipelines_prompt",
        "set_app_ci",
        "pipelines_run",
        "run_ci",
        "pipelines_cancel",
        "pipelines_retry",
        "list_ci_hosts",
        "add_ci_host",
        "test_ci_host",
    },
    "adoption": {
        "list_hosts",
        "set_app_host",
        "list_import_organizations",
        "organizations_candidates",
        "preview_organization_import",
        "organizations_preview",
        "import_organization",
        "organizations_import",
        "adoption_prompt",
        "apps_adopt",
        "preview_install",
        "projects_preview",
        "install_plan",
        "projects_plan",
        "suggest_adoption",
        "apps_suggest",
    },
    "matrix": {"list_matrix", "templates_list", "template_prompt", "templates_prompt"},
    "access": {
        "access_audit",
        "access_who",
        "access_grant",
        "access_revoke",
        "access_offboard",
        "access_sync",
    },
    "github": {
        "branch_protection",
        "security_branches",
        "repo_settings",
        "security_settings",
        "set_repo_settings",
        "security_configure",
        "repo_settings_default",
        "security_defaults",
        "set_repo_settings_default",
        "security_standardize",
        "github_branch_protection",
        "github_repo_settings",
    },
    "plugins": {"plugins_options_update"},
    "release_notes": {"releases_notes", "release_notes"},
    "secrets": {
        "services_secrets_list",
        "services_secrets_get",
        "services_secrets_create",
        "services_secrets_update",
        "services_secrets_retry",
        "services_secrets_delete",
        "services_secrets_log",
        "secrets_list",
        "secrets_set",
        "secrets_retry",
        "secrets_delete",
        "secrets_log",
        "secrets_connections",
        "secrets_tokens",
        "services_secrets_tokens_list",
        "secrets_revoke",
        "services_secrets_tokens_delete",
        "secrets_policy",
        "secrets_policy_get",
        "secrets_cap",
        "secrets_policy_update",
    },
    "next_actions": {"next_actions"},
}


@unittest.skipUnless(HAS_MCP, "mcp is not installed")
class RemotePackageTest(unittest.TestCase):
    def tools(self, register) -> set[str]:
        from action_platform.mcp.server import MCPServer

        server = MCPServer("action-platform")
        register(server, FakeRemote())

        return {t.name for t in asyncio.run(server.list_tools())}

    def internal(self) -> set[str]:
        from action_platform.mcp.server import MCPServer
        from action_platform.mcp.tools import remote as remote_tools

        server = MCPServer("action-platform")
        remote_tools.register(server, FakeRemote(), admin=True)

        return {t.name for t in asyncio.run(server.list_tools())}

    def test_each_concern_registers_its_own_tools(self):
        from action_platform.mcp.tools import remote as remote_tools

        for module in (*remote_tools.MODULES, *remote_tools.INTERNAL):
            name = module.__name__.rsplit(".", 1)[-1]

            with self.subTest(module=name):
                self.assertEqual(self.tools(module.register), CONCERNS[name])

    def test_the_package_registers_every_public_concern(self):
        from action_platform.mcp.tools import remote as remote_tools

        internal = {"jobs", "connections"}

        self.assertEqual(
            self.tools(remote_tools.register),
            set().union(*(v for k, v in CONCERNS.items() if k not in internal)),
        )

    def test_the_internals_are_served_only_with_admin(self):
        from action_platform.mcp.tools import remote as remote_tools

        names = self.tools(remote_tools.register)

        for internal in (
            "job_status",
            "job_logs",
            "test_connection",
            "connection_fix_prompt",
        ):
            with self.subTest(tool=internal):
                self.assertNotIn(internal, names)
                self.assertIn(internal, self.internal())


WIRE_PROJECTS = [
    {
        "id": "p1",
        "name": "Shop",
        "slug": "shop",
        "description": None,
        "team": {"id": "t1", "name": "Core"},
        "apps": [{"id": "d1", "name": "orders", "registry_id": "a1"}],
        "organization": {"id": "o2", "name": "Other"},
        "created_at": "2026-09-01T00:00:00",
        "tearing_down": False,
    }
]


def wire_freeze(id: str, project_id: str | None, app_ids: list[str]) -> dict:
    return {
        "id": id,
        "name": id,
        "starts_at": "2026-12-24T18:00:00",
        "ends_at": "2026-12-26T09:00:00",
        "repeat": "none",
        "criticalities": ["high", "critical"],
        "app_ids": app_ids,
        "project_id": project_id,
        "enabled": True,
        "can_edit": False,
        "created_at": "2026-11-01T00:00:00",
        "updated_at": "2026-11-01T00:00:00",
    }


WIRE_FREEZES = {
    "timezone": "America/Sao_Paulo",
    "items": [
        wire_freeze("org-wide", None, []),
        wire_freeze("shop", "p1", []),
        wire_freeze("shop-other-app", "p1", ["d9"]),
        wire_freeze("shop-orders", "p1", ["d1"]),
        wire_freeze("blog", "p2", []),
    ],
    "can_create_organization": False,
    "manageable_projects": [],
}

WIRE_REQUEST = {
    "id": "r1",
    "kind": "deploy",
    "action": "deploy_critical",
    "title": "orders 1.2.3 → prod",
    "status": "pending",
    "project": {"id": "p1", "name": "Shop"},
    "team": {"id": "t1", "name": "Core"},
    "app": {"id": "d1", "name": "orders"},
    "scope": "prod",
    "criticality": "critical",
    "version": "1.2.3",
    "requested_by": {"user_id": "u1", "name": "Ana"},
    "requested_via": "claude-code",
    "agent": True,
    "created_at": "2026-11-30T10:00:00",
    "opened_at": "2026-11-30T10:00:05",
    "expires_at": "2026-12-01T10:00:00",
    "decided_at": None,
    "emailed_at": None,
    "reason": None,
    "required": 1,
    "approvals": 0,
    "escalated": False,
    "approvers": [
        {
            "user_id": "u2",
            "name": "Bea",
            "rules": ["team_role:maintainer"],
            "decision": None,
            "eligible": True,
        }
    ],
    "decisions": [],
    "policy": {"source": "organization"},
    "snapshot": {"tag": "v1.2.3"},
    "can_decide": True,
    "why_not": None,
}
WIRE_APPROVALS = {
    "items": [WIRE_REQUEST],
    "counts": {"pending": 1, "history": 0, "to_decide": 1},
}


@unittest.skipUnless(HAS_MCP, "mcp is not installed")
class RemoteToolsOverTheWireTest(TempCase):
    def setUp(self):
        super().setUp()
        from action_platform.mcp.server import REMOTE_INSTRUCTIONS, MCPServer
        from action_platform.mcp.tools import remote as remote_tools
        from action_platform.remote import client

        self.sent: list[tuple[str, str, Any, Any]] = []

        def fake_request(method, url, body=None, token=None, **kwargs):
            self.sent.append((method, url, body, kwargs.get("organization")))
            path = url.split("?")[0]

            if path.endswith("/projects"):
                return WIRE_PROJECTS

            if path.endswith("/scopes"):
                return {"items": [], "kinds": ["web"], "criticalities": ["low"]}

            if path.endswith("/freezes"):
                return WIRE_FREEZES

            if path.endswith("/approvals"):
                return WIRE_APPROVALS

            if path.endswith(("/approve", "/reject")):
                return {**WIRE_REQUEST, "status": "approved"}

            if path.endswith("/deploy") and body and body.get("dry_run") is False:
                return {
                    "job": "j9",
                    "status": "queued",
                    "poll": "/api/v1/jobs/j9",
                    "approval": "r1",
                    "message": "waiting for approval: r1",
                }

            if "/observe/" in path:
                signal = path.rsplit("/", 1)[-1]

                if signal == "metrics" and "metric=errors" in url:
                    return {
                        "signal": "metrics",
                        "scope": "prod",
                        "available": False,
                        "detail": "no observability source for this app",
                        "observations": [],
                        "limits": {"since_minutes": 60, "limit": 100},
                    }

                if signal == "metrics":
                    return {
                        "signal": "metrics",
                        "scope": "prod",
                        "available": True,
                        "observations": [
                            {
                                "target": "api",
                                "scope": "prod",
                                "items": [
                                    {
                                        "name": "cpu",
                                        "unit": "percent",
                                        "points": [{"timestamp": 9, "value": 12.5}],
                                    }
                                ],
                            }
                        ],
                        "limits": {"since_minutes": 60, "limit": 100},
                    }

                if signal == "traces":
                    return {
                        "signal": "traces",
                        "scope": "prod",
                        "available": False,
                        "detail": "no observability source for this app",
                        "observations": [],
                        "limits": {"since_minutes": 60, "limit": 100},
                    }

                return {
                    "signal": signal,
                    "scope": "prod",
                    "available": True,
                    "observations": [
                        {
                            "target": "api",
                            "scope": "prod",
                            "items": [{"timestamp": 9, "message": "up", "stream": ""}],
                        }
                    ],
                    "limits": {"since_minutes": 60, "limit": 100},
                }

            if path.endswith("/insights"):
                return {
                    "scope": "project",
                    "project_id": "p1",
                    "section": "risk",
                    "period": 90,
                    "start": "2026-08-29T00:00:00Z",
                    "end": "2026-11-27T00:00:00Z",
                    "previous_start": "2026-05-31T00:00:00Z",
                    "collecting": [],
                    "risk": {"severity": {"critical": 1}},
                }

            return {"removed": ["d1"], "repositories": [], "job": "j1"}

        self.patch(client, "_request", fake_request)
        self.server = MCPServer("action-platform", instructions=REMOTE_INSTRUCTIONS)
        remote_tools.register(self.server, Remote("https://p.example", "tok"))

    def call(self, tool: str, args: dict[str, Any]):
        result = asyncio.run(self.server.call_tool(tool, args))

        return result.structured_content.get("result", result.structured_content)

    def test_tools_find_rows_through_the_real_client(self):
        self.assertEqual(
            self.call("remove_app", {"id": "a1", "dry_run": False}),
            {"removed": ["d1"], "repositories": [], "job": "j1"},
        )
        self.assertEqual(
            self.sent[-1][:2],
            ("DELETE", "https://p.example/api/v1/projects/p1/apps/d1"),
        )
        self.assertEqual(self.sent[-1][3], "o2")

        self.call("scopes_list", {"id": "a1"})
        self.assertEqual(
            self.sent[-1][1], "https://p.example/api/v1/projects/p1/apps/d1/scopes"
        )

    def test_metrics_delivery_reads_the_window_of_one_project_and_of_the_organization(
        self,
    ):
        found = self.call(
            "metrics_delivery", {"section": "risk", "since": "90d", "project": "shop"}
        )

        self.assertEqual(found["risk"], {"severity": {"critical": 1}})
        method, url, _, organization = self.sent[-1]
        self.assertEqual(method, "GET")
        self.assertIn("scope=project", url)
        self.assertIn("period=90", url)
        self.assertIn("section=risk", url)
        self.assertEqual(organization, "o2")

        self.call("metrics_delivery", {})
        self.assertEqual(self.sent[-1][3], "o2")
        self.assertIn("scope=org", self.sent[-1][1])
        self.assertIn("period=30", self.sent[-1][1])
        self.assertIn("section=delivery", self.sent[-1][1])

    def test_logs_query_reads_the_app_in_its_project_and_scope(self):
        found = self.call(
            "logs_query", {"id": "a1", "scope": "prod", "since": 30, "filter": "up"}
        )

        self.assertTrue(found["available"])
        self.assertEqual(found["observations"][0]["items"][0]["message"], "up")
        method, url, _, organization = self.sent[-1]
        self.assertEqual(method, "GET")
        self.assertIn("/api/v1/projects/p1/apps/d1/observe/logs?", url)
        self.assertIn("scope=prod", url)
        self.assertIn("since=30", url)
        self.assertIn("filter=up", url)
        self.assertEqual(organization, "o2")

    def test_metrics_query_answers_series_per_target(self):
        found = self.call(
            "metrics_query", {"id": "a1", "scope": "prod", "metric": "cpu", "since": 30}
        )

        self.assertTrue(found["available"])
        self.assertEqual(
            found["series"],
            [
                {
                    "target": "api",
                    "name": "cpu",
                    "unit": "percent",
                    "points": [{"timestamp": 9, "value": 12.5}],
                }
            ],
        )
        method, url, _, organization = self.sent[-1]
        self.assertEqual(method, "GET")
        self.assertIn("/api/v1/projects/p1/apps/d1/observe/metrics?", url)
        self.assertIn("metric=cpu", url)
        self.assertIn("scope=prod", url)
        self.assertIn("since=30", url)
        self.assertEqual(organization, "o2")

    def test_metrics_query_of_an_app_nothing_reads_answers_why(self):
        found = self.call(
            "metrics_query", {"id": "a1", "scope": "prod", "metric": "errors"}
        )

        self.assertFalse(found["available"])
        self.assertEqual(found["detail"], "no observability source for this app")
        self.assertEqual(found["series"], [])

    def test_metrics_query_refuses_a_metric_it_does_not_know(self):
        from mcp.server.mcpserver.exceptions import ToolError

        with self.assertRaises(ToolError):
            self.call("metrics_query", {"id": "a1", "scope": "prod", "metric": "disk"})

    def test_logs_tail_passes_its_cursor_over_the_last_minutes(self):
        self.call("logs_tail", {"id": "a1", "scope": "prod", "after": 1700000000000})

        url = self.sent[-1][1]
        self.assertIn("after=1700000000000", url)
        self.assertIn("since=15", url)

    def test_alerts_list_reads_the_alerts_signal(self):
        self.call("alerts_list", {"id": "a1", "scope": "prod"})

        self.assertIn("/observe/alerts?", self.sent[-1][1])

    def test_an_app_nothing_reads_answers_why(self):
        found = self.call("traces_list", {"id": "a1", "scope": "prod"})

        self.assertFalse(found["available"])
        self.assertEqual(found["detail"], "no observability source for this app")

    def test_the_window_beyond_a_day_is_refused(self):
        from mcp.server.mcpserver.exceptions import ToolError

        with self.assertRaises(ToolError):
            self.call("logs_query", {"id": "a1", "scope": "prod", "since": 5000})

    def test_metrics_delivery_refuses_a_window_it_does_not_know(self):
        from mcp.server.mcpserver.exceptions import ToolError

        with self.assertRaises(ToolError):
            self.call("metrics_delivery", {"since": "14d"})

    def test_the_insights_tool_keeps_its_period_and_overview_default(self):
        self.call("insights", {})
        self.assertIn("section=overview", self.sent[-1][1])

        found = self.call(
            "insights", {"section": "risk", "period": 90, "project": "shop"}
        )

        self.assertEqual(found["risk"], {"severity": {"critical": 1}})
        method, url, _, organization = self.sent[-1]
        self.assertEqual(method, "GET")
        self.assertTrue(url.startswith("https://p.example/api/v1/insights?"))
        self.assertIn("scope=project", url)
        self.assertIn("id=p1", url)
        self.assertIn("period=90", url)
        self.assertIn("section=risk", url)
        self.assertEqual(organization, "o2")

        self.call("insights", {})
        self.assertIn("scope=org", self.sent[-1][1])
        self.assertNotIn("id=", self.sent[-1][1])
        self.assertIn("period=30", self.sent[-1][1])

    def freeze_ids(self, args: dict[str, Any]) -> list[str]:
        found = self.call("list_freezes", args)
        method, url, body, _ = self.sent[-1]
        self.assertEqual(
            (method, url, body), ("GET", "https://p.example/api/v1/freezes", None)
        )
        self.assertEqual(found["timezone"], "America/Sao_Paulo")

        return [f["id"] for f in found["items"]]

    def test_list_approvals_reads_the_pending_requests(self):
        found = self.call("list_approvals", {})
        method, url, body, _ = self.sent[-1]

        self.assertEqual(
            (method, url, body),
            ("GET", "https://p.example/api/v1/approvals?status=pending", None),
        )
        self.assertEqual(found["counts"]["to_decide"], 1)
        self.assertEqual(found["items"][0]["id"], "r1")

    def test_list_approvals_of_a_project(self):
        self.call("list_approvals", {"project": "shop", "status": "history"})

        self.assertEqual(
            self.sent[-1][1],
            "https://p.example/api/v1/approvals?status=history&project=p1",
        )
        self.assertEqual(self.sent[-1][3], "o2")

    def test_decide_approval_posts_the_decision_and_the_note(self):
        for decision in ("approve", "reject"):
            with self.subTest(decision=decision):
                self.call(
                    "decide_approval", {"id": "r1", "decision": decision, "note": "ok"}
                )

                self.assertEqual(
                    self.sent[-1][:3],
                    (
                        "POST",
                        f"https://p.example/api/v1/approvals/r1/{decision}",
                        {"note": "ok"},
                    ),
                )

    def test_a_deploy_waiting_for_approval_answers_with_the_request(self):
        found = self.call(
            "deployments_create", {"id": "a1", "stage": "prod", "dry_run": False}
        )

        self.assertEqual(found["approval"], "r1")
        self.assertEqual(found["message"], "waiting for approval: r1")
        self.assertFalse(any("/jobs/" in url for _, url, _, _ in self.sent))

    def test_list_freezes_reads_every_freeze_the_caller_sees(self):
        self.assertEqual(
            self.freeze_ids({}),
            ["org-wide", "shop", "shop-other-app", "shop-orders", "blog"],
        )
        self.assertIsNone(self.sent[-1][3])

    def test_list_freezes_of_a_project(self):
        self.assertEqual(
            self.freeze_ids({"project": "shop"}),
            ["org-wide", "shop", "shop-other-app", "shop-orders"],
        )
        self.assertEqual(self.sent[-1][3], "o2")

    def test_list_freezes_of_an_app(self):
        self.assertEqual(
            self.freeze_ids({"app": "a1"}), ["org-wide", "shop", "shop-orders"]
        )
        self.assertEqual(self.sent[-1][3], "o2")

    def test_list_freezes_of_an_unknown_project_is_an_error(self):
        with self.assertRaises(Exception) as caught:
            self.call("list_freezes", {"project": "nope"})

        self.assertIn("no project 'nope'", str(caught.exception))
        self.assertFalse(any(url.endswith("/freezes") for _, url, _, _ in self.sent))

    def test_list_projects_keeps_what_the_platform_sent(self):
        (row,) = self.call("list_projects", {"organization": "other"})

        self.assertEqual(row["organization"], {"id": "o2", "name": "Other"})
        self.assertEqual(row["apps"][0]["registry_id"], "a1")
        self.assertIs(row["tearing_down"], False)
        self.assertEqual(self.sent[-1][3], "other")


@unittest.skipUnless(HAS_MCP, "mcp is not installed")
class ReleaseNotesToolTest(TempCase):
    def setUp(self):
        super().setUp()
        from action_platform.mcp.server import REMOTE_INSTRUCTIONS, MCPServer
        from action_platform.mcp.tools import remote as remote_tools
        from action_platform.remote import client

        self.sent: list[tuple[str, str, Any]] = []
        self.status = "done"

        def fake_request(method, url, body=None, token=None, **kwargs):
            self.sent.append((method, url.split("?")[0], body))
            path = url.split("?")[0]

            if path.endswith("/projects"):
                return WIRE_PROJECTS

            if path.endswith("/ai/release_notes"):
                return {"job_id": "j9", "task": "release_notes"}

            if "/ai/jobs/" in path:
                return {
                    "job_id": "j9",
                    "task": "release_notes",
                    "status": self.status,
                    "result": {
                        "task": "release_notes",
                        "value": {"headline": "Notes"},
                        "prompt_version": "v1",
                        "digest": "d",
                        "provider": "xai",
                        "model": "grok-4.7",
                        "dropped": [{"field": "fixes[1]", "reason": "cites no input"}],
                        "reused": False,
                        "result_id": "r9",
                    }
                    if self.status == "done"
                    else None,
                }

            return {
                "tag": "v2.0.0",
                "url": "https://h/releases/v2.0.0",
                "body": "Notes\n\n---\n<!-- conventional changelog -->\n\n## v2.0.0",
                "dry_run": body["dry_run"],
            }

        self.patch(client, "_request", fake_request)
        self.server = MCPServer("action-platform", instructions=REMOTE_INSTRUCTIONS)
        remote_tools.register(self.server, Remote("https://p.example", "tok"))

    def call(self, args: dict[str, Any]):
        result = asyncio.run(self.server.call_tool("releases_notes", args))

        return result.structured_content.get("result", result.structured_content)

    def test_a_dry_run_starts_the_task_and_answers_the_body_unwritten(self):
        answer = self.call({"id": "a1", "tag": "v2.0.0"})

        base = "https://p.example/api/v1/projects/p1/apps/d1"
        self.assertIn(
            ("POST", f"{base}/ai/release_notes", {"params": {"tag": "v2.0.0"}}),
            self.sent,
        )
        self.assertEqual(
            self.sent[-1],
            (
                "POST",
                f"{base}/releases/v2.0.0/notes",
                {"result_id": "r9", "dry_run": True},
            ),
        )
        self.assertTrue(answer["dry_run"])
        self.assertTrue(answer["body"].startswith("Notes"))
        self.assertEqual((answer["provider"], answer["model"]), ("xai", "grok-4.7"))
        self.assertEqual(answer["dropped"][0]["field"], "fixes[1]")

    def test_writing_reuses_the_job_without_asking_the_model_again(self):
        answer = self.call({"id": "a1", "tag": "v2.0.0", "dry_run": False, "job": "j9"})

        self.assertFalse(any(u.endswith("/ai/release_notes") for _, u, _ in self.sent))
        self.assertEqual(self.sent[-1][2], {"result_id": "r9", "dry_run": False})
        self.assertFalse(answer["dry_run"])

    def test_a_failed_run_is_an_error(self):
        self.status = "failed"

        with self.assertRaises((ToolError, UnexpectedToolError)):
            self.call({"id": "a1", "tag": "v2.0.0"})
