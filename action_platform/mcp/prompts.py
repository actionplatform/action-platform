"""Prompts that put the tools in the order a platform task actually needs.

The costly mistakes live in the order: pushing before the user saw the
repository name, deploying before preflight, opening a pull request from a
branch that fails git-flow, releasing from the wrong branch.
"""

from __future__ import annotations

from typing import Any

from action_platform.core.deploy_rule import RULE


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
            "3. For each dependency call services_add; pick the provider from context "
            "(docker locally, aws-* when the cloud is AWS).\n"
            "4. Show projects_get and the files that matter: platform.toml, DEPLOY.md, "
            "requirements/ when a cloud was added.\n"
            "5. Say the repository that projects_push would create — owner/name, private "
            "unless the user asked for public — and wait for a yes before calling it. "
            "With no owner in the answer of projects_init, ask for one first.\n\n"
            f"{RULE}\n\n"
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
            "and the release URL. Say that the release publishes nothing by itself: "
            "the platform dispatches the target's workflow on that tag when a deploy "
            "is created (PyPI, npm, Packagist… for stable; the test index for rc).\n\n"
            f"{RULE}"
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
            "5. If apps_diagnose is not ok, propose deployments_rollback — and confirm before calling it.\n\n"
            f"{RULE}"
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
            "default branch — one of the exceptions the hooks allow — then branches_audit.\n"
            "5. Read each workflow of the deploy targets: one triggered by "
            "`release: published` or `push: tags` is reported, not edited, and the "
            "move to `workflow_dispatch` is proposed on its own branch.\n\n"
            f"{RULE}"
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
            f"{RULE}\n\n"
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
            "3. Change the clone with apps_configure, apps_cloud or services_add.\n"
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
            "releases_list shows it.\n"
            "6. A stable version of what develop holds is a promotion, not a release from "
            "develop: branches_checkout(branch='develop'), pull_requests_propose and "
            "pull_requests_open with base main/master, pull_requests_merge, then "
            "releases_create(branch='master'). A refusal coded `already_released` names "
            "its `next_step`: follow it.\n\n"
            "A release publishes nothing by itself. "
            f"{RULE}"
        )

    @mcp.prompt(
        title="Deploy",
        description="Check readiness, preflight an app's deploy, deploy on approval, follow it, verify with apps_diagnose.",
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
            "which waits for the check and answers the readiness.\n"
            "4. Call deployments_create with dry_run=true, stage and version=<that release>. That is preflight: tooling, template "
            "validation, credentials. Relay any error verbatim.\n"
            "5. Say the target, scope and version that would go live and wait for a yes.\n"
            "6. Call deployments_create with dry_run=false, the same stage and version, and background=true; "
            "follow it with deployments_wait, and deployments_logs (after=next) for what it wrote.\n"
            "7. Call apps_diagnose and report status and URL. If it is not ok, say so "
            "and stop; rolling back is done from the web app or the CLI on a checkout.\n\n"
            f"{RULE}"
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
            "4. Call organizations_import, which waits for the import. Report the result: projects, apps, "
            "teams, invitations (emailed when the platform has SMTP; members_invitations_list "
            "has their links) and every skipped entry with its reason.\n"
            "5. For each app whose pipeline already builds and deploys it: "
            "list_ci_hosts (add_ci_host for a Jenkins server, with the token in an "
            "environment variable the user names), set_app_ci with the job, "
            "pipelines_link(sync=true) to see its runs, and deployments_record for a "
            "release the pipeline already shipped.\n"
            "6. Imported repositories without platform.toml are apps but not on the "
            "platform's rules yet: list them, and say the platform files are "
            "installed one app at a time from the web app (open the app, pick type "
            "and CI, Commit changes).\n"
            "7. A pipeline triggered by `release: published` or `push: tags` is "
            "reported, and its move to `workflow_dispatch` is proposed.\n\n"
            f"{RULE}"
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
            "4. Report the registry_id and show apps_get.\n\n"
            f"{RULE}"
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

    @mcp.prompt(
        title="Review access",
        description="Audit who has access to the organization's services and bring it in line, one change at a time.",
    )
    def review_access(person: str = "", service: str = "") -> str:
        return (
            "Review access on the hosted platform.\n\n"
            f"Person: {person or 'everyone'}. Service: {service or 'every service'}.\n\n"
            "1. Call organizations_whoami; access tools need org.manage with an admin-scoped token.\n"
            "2. Call access_audit: the services, the drift of each, members with no account "
            "linked. A service that is not imported yet is imported with access_sync first; "
            "show its dry run and wait for a yes.\n"
            "3. For one person or one service call access_who.\n"
            "4. Every change (access_grant, access_revoke, access_offboard, access_sync) is a "
            "dry run first: show it, wait for an explicit yes, then repeat with apply=true.\n"
            "5. Report each change's status: applied, refused or failed."
        )

    @mcp.prompt(
        title="Manage members",
        description="Invite people, set roles and teams, with the role shown and a yes for every change.",
    )
    def manage_members(email: str = "", role: str = "member") -> str:
        return (
            "Change who belongs to the organization.\n\n"
            f"Person: {email or 'ask the user'}. Organization role: {role}.\n\n"
            "1. Call organizations_whoami, then members_list, teams_list and members_invitations_list.\n"
            "2. An organization role is owner, admin or member; a member also gets team roles "
            "(maintainer, deployer, developer, viewer) from teams. Say the role and the teams "
            "and wait for a yes before members_invitations_create, teams_members_add, teams_members_update, members_role, "
            "teams_members_remove or members_remove.\n"
            "3. members_invitations_create answers a link when the platform has no SMTP: give it to the user.\n"
            "4. Only an owner invites or removes an owner. A refusal names the missing "
            "permission: report it and stop."
        )

    @mcp.prompt(
        title="Fix vulnerabilities",
        description="Read what is vulnerable in production and open the fix pull request on approval.",
    )
    def fix_vulnerabilities(project: str = "", app: str = "") -> str:
        return (
            "Fix the known vulnerabilities of a project.\n\n"
            f"Project: {project or 'projects_list'}. App: {app or 'every app with a fix'}.\n\n"
            "1. Call security_list with filter=prod: what runs in production first, then what "
            "has a fixed version. scanned_at null means call security_scan.\n"
            "2. Show the findings by severity and the apps they affect.\n"
            "3. On a yes call security_open for the app: it opens the pull request on its code "
            "host. A transitive dependency that needs a lockfile change goes through "
            "pull_requests_fix with kind=security.\n"
            "4. Once the pull request merges, releases_create and deployments_create carry the "
            "fix to the scope; each is a dry run first.\n"
            "5. A leaked secret is already exposed: tell the user to revoke it first."
        )

    @mcp.prompt(
        title="Unblock a held change",
        description="Find why a deploy, release or merge is frozen or waiting for approval and decide it.",
    )
    def unblock(app: str = "") -> str:
        return (
            "Find out why a change on the hosted platform is held.\n\n"
            f"App: {app or 'apps_context or apps_list'}.\n\n"
            "1. A tool answered `frozen`: call deployments_freezes and report the window and "
            "who set it. A freeze is not worked around.\n"
            "2. A tool answered `waiting for approval: <id>`: call deployments_approvals, show "
            "the request and what its approvers were shown.\n"
            "3. If the user may decide it (can_decide), wait for an explicit yes, then call "
            "deployments_decide with approve or reject and a note. The requester cannot "
            "approve their own request while another approver exists.\n"
            "4. After an approval the held action runs; when the request was cancelled, repeat "
            "the action."
        )

    @mcp.prompt(
        title="Fix a failed CI run",
        description="Read the failing check and its log, then fix it on a git-flow branch or with Fix with AI.",
    )
    def fix_ci(app: str = "", ref: str = "") -> str:
        return (
            "Fix a failing CI run of an app on the hosted platform.\n\n"
            f"App: {app or 'apps_context or apps_list'}. Ref: {ref or 'the default branch'}.\n\n"
            "1. Call pipelines_checks for the ref: which checks failed.\n"
            "2. Call pipelines_logs for the failed run and quote the decisive lines.\n"
            "3. Call pipelines_prompt for the brief that repairs it, or, with a yes, "
            "pull_requests_fix with kind=ci and the run number to have the platform's AI open "
            "a draft pull request.\n"
            "4. A manual fix starts with branches_start, is committed as a Conventional Commit "
            "and opened with pull_requests_propose and pull_requests_open.\n"
            "5. pipelines_run re-runs the pipeline: say it executes the pipeline and wait for a yes."
        )

    @mcp.prompt(
        title="How are we delivering",
        description="Read delivery and risk figures for the organization or a project and point at what needs attention.",
    )
    def delivery_review(project: str = "", since: str = "30d") -> str:
        return (
            "Review how delivery is going.\n\n"
            f"Project: {project or 'the whole organization'}. Window: {since}.\n\n"
            "1. Call metrics_delivery with section=delivery, then section=risk; since is "
            "7d, 30d or 90d.\n"
            "2. Durations are seconds and rates 0 to 1: say days and percent. `collecting` "
            "names figures with no data yet: say so.\n"
            "3. Point at what needs attention: failing deploys, apps with critical findings, "
            "stale releases. No figure is per person.\n"
            "4. Offer the next tool for each: apps_diagnose, security_list, releases_list."
        )
