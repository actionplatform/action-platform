"""Prompts that put the tools in the order a platform task actually needs.

The costly mistakes live in the order: pushing before the user saw the
repository name, deploying before preflight, opening a pull request from a
branch that fails git-flow, releasing from the wrong branch.
"""

from __future__ import annotations

from typing import Any


def register(mcp: Any) -> None:
    @mcp.prompt(
        title="New service",
        description="Scaffold a service from the templates, add its cloud and dependencies, push on approval.",
    )
    def new_service(
        name: str = "", stack: str = "python", cloud: str = "", services: str = ""
    ) -> str:
        return (
            "Create a new service on the platform.\n\n"
            f"Name: {name or 'ask the user'}. Stack: {stack}. Cloud: {cloud or 'none yet'}. "
            f"Dependencies: {services or 'none'}.\n\n"
            "1. Call templates_list and pick the `web` template for the stack; when "
            "several exist, ask which unless the user named one.\n"
            "2. Ask the licence (mit, apache-2.0 or none) and confirm the owner. Call "
            "projects_init with type=web, the stack, the name, the licence and ci=github "
            "unless the user uses GitLab or Jenkins. Pass `cloud` only when one was named.\n"
            "3. For each dependency call apps_service; pick the provider from context "
            "(docker locally, aws-* when the cloud is AWS).\n"
            "4. Show projects_get and the files that matter: platform.toml, DEPLOY.md, "
            "requirements/ when a cloud was added.\n"
            "5. Say the repository that projects_push would create — owner/name, private "
            "unless the user asked for public — and wait for a yes before calling it. "
            "With no owner in the answer of projects_init, ask for one first.\n\n"
            "Never call projects_push in the same turn as projects_init."
        )

    @mcp.prompt(
        title="Ship a feature",
        description="Start a git-flow branch, work, audit, and open the pull request on approval.",
    )
    def ship_feature(issue: str = "", summary: str = "") -> str:
        return (
            "Take a change from idea to pull request under git-flow.\n\n"
            f"Issue or ticket: {issue or 'ask the user — a branch needs a code'}. "
            f"Summary: {summary or 'ask what the change is'}.\n\n"
            "1. Decide the kind from the intent: new capability → feature, bug in "
            "development → bugfix, production incident → hotfix, everything else by "
            "its Conventional Commit type (chore, docs, refactor, test, ci, perf). "
            "branches_rules lists them.\n"
            "2. Call branches_start with the kind, the code and a two-word slug. It picks "
            "develop or main as base; never commit on those directly.\n"
            "3. Make the change in small Conventional Commits: `type(scope): description`, "
            "one concern per commit, files staged explicitly.\n"
            "4. Call branches_audit. Fix every problem it lists before going on.\n"
            "5. Call pull_requests_propose and show head → base, title and body.\n"
            "6. On approval call pull_requests_open. For release or hotfix branches, "
            "remind the user a second pull request into develop follows the merge."
        )

    @mcp.prompt(
        title="Cut a release",
        description="Preview the next version and changelog, publish only on approval; rc off main.",
    )
    def cut_release(level: str = "patch") -> str:
        return (
            f"Cut a {level} release.\n\n"
            "1. Call projects_get and branches_audit; a dirty tree or a branch that "
            "fails git-flow stops here — say what to fix.\n"
            "2. Call releases_create with dry_run=true. Report the current and next version "
            "and the changelog. On main/master the version is stable; on any other "
            "branch it is X.Y.Z-rc.N and the release is marked pre-release — say which "
            "case applies and why.\n"
            "3. An empty changelog means the commits are not Conventional Commits; "
            "stop and explain instead of releasing an empty entry.\n"
            "4. On approval call releases_create again with dry_run=false and report the tag "
            "and the release URL. Mention that the publish workflow runs from the "
            "release (PyPI, npm, Packagist… for stable; the test index for rc)."
        )

    @mcp.prompt(
        title="Deploy",
        description="Preflight, deploy on approval, verify with apps_diagnose.",
    )
    def deploy_project(stage: str = "") -> str:
        return (
            "Deploy the current version.\n\n"
            f"Stage: {stage or 'from the branch — main/master is prod, anything else dev'}.\n\n"
            "1. Call projects_get; without a [deploy] target offer apps_cloud and stop.\n"
            "2. Call deployments_create with dry_run=true. That is preflight: tooling, template "
            "validation, credentials. Relay any error verbatim; 'no provider installed' "
            "means the target's provider package is missing.\n"
            "3. Say the target, stage and version that would go live and wait for a yes.\n"
            "4. Call deployments_create with dry_run=false, then apps_diagnose. Report status and URL.\n"
            "5. If apps_diagnose is not ok, propose deployments_rollback — and confirm before calling it."
        )

    @mcp.prompt(
        title="Adopt an existing repository",
        description="Bring a repo that was not generated by the platform onto it, without touching its code.",
    )
    def adopt_repository(ci: str = "github") -> str:
        return (
            "Install the platform in an existing repository.\n\n"
            f"CI: {ci}.\n\n"
            "1. Call projects_install with dry_run=true. Show created and kept: "
            "nothing that exists is overwritten, and app code and deploy files are "
            "not touched.\n"
            "2. Explain what changes for the team from that moment: Conventional "
            "Commits, work on <kind>/<code> branches, main/develop refuse direct "
            "commits. If the repo used another commit style, say so before proceeding.\n"
            "3. On approval call projects_install with dry_run=false. Hooks are "
            "installed into .git/hooks; every other clone runs projects_hooks once.\n"
            "4. Suggest the commit `chore(platform): install action-platform` on the "
            "default branch — one of the exceptions the hooks allow — then branches_audit."
        )

    @mcp.prompt(
        title="Fix git-flow",
        description="Diagnose and repair a branch that violates git-flow before it reaches a pull request.",
    )
    def fix_gitflow() -> str:
        return (
            "Repair git-flow violations on the current branch.\n\n"
            "1. Call branches_audit and branches_rules. Map each problem to a fix:\n"
            "   - wrong branch name → `git branch -m <kind>/<code>-slug`\n"
            "   - commits on main/develop → branches_start from the same base, "
            "cherry-pick them, reset the protected branch to origin\n"
            "   - non-conventional messages → `git commit --amend` for the last one, "
            "`git rebase -i` to reword older ones\n"
            "2. Every fix rewrites history: show the exact commands and the new "
            "messages, and wait for a yes. Never rewrite commits already pushed to a "
            "shared branch without saying so.\n"
            "3. If violations got through, the hooks are missing: call projects_hooks.\n"
            "4. Re-run branches_audit until it reports ok."
        )


def register_remote(mcp: Any) -> None:
    """The same tasks on a hosted platform: apps live in projects, the clone is the platform's, every change is a branches_commit on a git-flow branch."""

    @mcp.prompt(
        title="New app",
        description="Generate an app from the templates inside a project; the repository is created on approval.",
    )
    def new_app(
        project: str = "", name: str = "", stack: str = "python", cloud: str = ""
    ) -> str:
        return (
            "Create a new app on the hosted platform.\n\n"
            f"Project: {project or 'ask the user — projects_list shows them, projects_create when none fits'}. "
            f"Name: {name or 'ask the user'}. Stack: {stack}. Cloud: {cloud or 'none yet'}.\n\n"
            "1. Call organizations_whoami; without project.manage stop and say who can grant it.\n"
            "2. Call templates_list and pick the `web` template for the stack; when "
            "several exist, ask which unless the user named one.\n"
            "3. Say the repository apps_init will create — owner, name, public or "
            "private — and wait for a yes: apps_init pushes at once.\n"
            "4. Call apps_init with the project, type=web, the stack, the name and "
            "ci=github unless the host is GitLab or Bitbucket. Pass `cloud` only "
            "when one was named.\n"
            "5. Report the registry_id it answers with — every other app tool takes "
            "it — and show apps_get.\n\n"
            "Never call apps_init in the same turn as the question."
        )

    @mcp.prompt(
        title="Ship a change",
        description="Edit an app's configuration on the platform, commit on a git-flow branch, open the pull request on approval.",
    )
    def ship_change(app: str = "", issue: str = "", summary: str = "") -> str:
        return (
            "Take a configuration change from idea to pull request on the hosted platform.\n\n"
            f"App: {app or 'apps_context or apps_list'}. "
            f"Issue or ticket: {issue or 'ask the user — a branch needs a code'}. "
            f"Summary: {summary or 'ask what the change is'}.\n\n"
            "1. Call apps_sync so the platform's clone is current, then apps_manifest.\n"
            "2. Decide the kind from the intent (feature, bugfix, hotfix, chore, docs, "
            "refactor, test, ci, perf); branches_rules lists them.\n"
            "3. Change the clone with apps_configure, apps_cloud or apps_service.\n"
            "4. Call branches_commit with a Conventional Commit message, branch_kind, "
            "branch_code and a slug; the platform creates the branch and refuses a "
            "commit on main, master or develop.\n"
            "5. Call branches_audit and pull_requests_propose; show head → base, title "
            "and body and wait for a yes.\n"
            "6. On approval call pull_requests_open — or, when the user agreed up "
            "front, branches_commit with pull_request=true does branch, commit, push "
            "and pull request in one call."
        )

    @mcp.prompt(
        title="Cut a release",
        description="Preview the next version and changelog of an app, publish only on approval; rc off main.",
    )
    def cut_release(app: str = "", level: str = "patch") -> str:
        return (
            f"Cut a {level} release of an app on the hosted platform.\n\n"
            f"App: {app or 'apps_context or apps_list'}.\n\n"
            "1. Call organizations_whoami; without app.release stop and say who can grant it.\n"
            "2. Call apps_sync, then branches_audit; a branch that fails git-flow stops "
            "here — say what to fix.\n"
            "3. Call releases_create with dry_run=true. Report the current and next version "
            "and the changelog. From main/master the version is stable; pass `branch` "
            "for another branch and the version is X.Y.Z-rc.N, marked pre-release — "
            "say which case applies and why.\n"
            "4. An empty changelog means the commits are not Conventional Commits; "
            "stop and explain instead of releasing an empty entry.\n"
            "5. On approval call releases_create again with dry_run=false and report the tag; "
            "releases_list shows it."
        )

    @mcp.prompt(
        title="Deploy",
        description="Check readiness, preflight an app's deploy, deploy on approval, follow the job, verify with apps_diagnose.",
    )
    def deploy_app(app: str = "", stage: str = "", version: str = "") -> str:
        return (
            "Deploy an app on the hosted platform.\n\n"
            f"App: {app or 'apps_context or apps_list'}. "
            f"Scope: {stage or 'ask — scopes_list shows them'}. "
            f"Release: {version or 'the one the user names, else the latest in releases_list'}.\n\n"
            "1. Call apps_get; without a deploy target offer apps_cloud (then "
            "branches_commit on a branch and a pull request) and stop.\n"
            "2. Call scopes_list; the scope must exist and its criticality must "
            "take the release (medium and above refuse candidates).\n"
            "3. Call releases_readiness for the release and the scope. blocked: relay "
            "each failing check with its fix and stop. No row: releases_recheck, "
            "follow the job with job_status, then read releases_readiness again.\n"
            "4. Call deployments_create with dry_run=true, stage and version=<that release>. That is preflight: tooling, template "
            "validation, credentials. Relay any error verbatim.\n"
            "5. Say the target, scope and version that would go live and wait for a yes.\n"
            "6. Call deployments_create with dry_run=false, the same stage and version, and background=true; "
            "follow it with deployments_wait, and deployments_logs (after=next) for what it wrote.\n"
            "7. Call apps_diagnose and report status and URL. If it is not ok, say so "
            "and stop; rolling back is done from the web app or the CLI on a checkout."
        )

    @mcp.prompt(
        title="Adopt an organization",
        description="Preview a GitHub organization, GitLab group or Bitbucket workspace, import the picked repositories, teams and people on approval, connect each app's existing pipeline.",
    )
    def adopt_organization(host: str = "", organization: str = "") -> str:
        return (
            "Bring a GitHub organization, GitLab group or Bitbucket workspace onto "
            "the hosted platform.\n\n"
            f"Code host: {host or 'list_hosts — a GitHub, GitLab or Bitbucket host'}. "
            f"Organization: {organization or 'ask — organizations_candidates shows them'}.\n\n"
            "1. Call organizations_whoami; without org.manage and an admin-scoped token stop and "
            "say who can grant it.\n"
            "2. Call organizations_preview. Show the repositories (skip archived "
            "ones unless asked; imported_as means already an app), the teams and "
            "the people with their status and host role, and what the preview's "
            "limits say the host cannot provide, and let the user pick.\n"
            "3. Say what organizations_import will create — projects, apps, teams, "
            "invitations and the role they get — and wait for a yes.\n"
            "4. Call organizations_import, then job_status until the job is done or "
            "failed; job_logs shows its progress. Report the result: projects, apps, "
            "teams, invitations (emailed when the platform has SMTP; members_invitations "
            "has their links) and every skipped entry with its reason.\n"
            "5. For each app whose pipeline already builds and deploys it: "
            "list_ci_hosts (add_ci_host for a Jenkins server, with the token in an "
            "environment variable the user names), set_app_ci with the job, "
            "pipelines_link(sync=true) to see its runs, and deployments_record for a "
            "release the pipeline already shipped.\n"
            "6. Imported repositories without platform.toml are apps but not on the "
            "platform's rules yet: list them, and say the platform files are "
            "installed one app at a time from the web app (open the app, pick type "
            "and CI, Commit changes)."
        )

    @mcp.prompt(
        title="Adopt a repository",
        description="Register an existing repository as an app in a project; install the platform files when it has none.",
    )
    def adopt_repository(project: str = "", url: str = "", ci: str = "") -> str:
        return (
            "Bring an existing repository onto the hosted platform.\n\n"
            f"Project: {project or 'ask — projects_list shows them, projects_create when none fits'}. "
            f"Repository: {url or 'ask for the git url'}. CI: {ci or 'from the remote'}.\n\n"
            "1. Call apps_add with the project and the url. A `needs_install` refusal "
            "means the repository has no platform.toml: say what the platform would "
            "add (platform.toml, code quality, CI, AGENTS.md, hooks) and, on "
            "approval, call apps_add again with install_type (and install_ci).\n"
            "2. The installed files sit uncommitted in the platform's clone: call "
            "branches_commit with `chore(platform): install action-platform`, "
            "branch_kind=chore, a branch_code and pull_request=true.\n"
            "3. Explain what changes for the team from that moment: Conventional "
            "Commits, work on <kind>/<code> branches, main/develop refuse direct "
            "commits.\n"
            "4. Report the registry_id and show apps_get."
        )

    @mcp.prompt(
        title="Where am I",
        description="Recognise the checkout, the app, the project and what the token allows before acting.",
    )
    def orient() -> str:
        return (
            "Find out where you are on the hosted platform before doing anything.\n\n"
            "1. Call organizations_whoami: account, organization, role, the token's scope and "
            "reach, the permissions that result.\n"
            "2. Call apps_context on the working directory: when its git remote "
            "is an app on the platform it names the app, the project and the "
            "organization; otherwise offer apps_add.\n"
            "3. Call projects_list (and apps_list) when the user speaks of something "
            "else than the checkout.\n"
            "4. Say in one paragraph what you can do here and what you cannot, and "
            "which role or scope would be needed for the rest. Do not act yet."
        )
