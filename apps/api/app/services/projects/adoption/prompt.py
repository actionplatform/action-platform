"""The adoption prompt: one app's install plan as a self-contained Markdown brief any coding agent can follow."""

from __future__ import annotations

import json
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session as DbSession

from action_platform.core.ai.masking import redact
from action_platform.core.flow import gitflow
from app.core.db.models import App, Job, Organization, Project
from app.core.errors import NotFound
from app.services.briefs import Brief, compact, plural, repo_of
from app.services.projects.adoption.install import MESSAGE, UPDATE_MESSAGE
from app.services.projects.adoption.service import JOB_KIND

LOOKBACK = 50


NO_PLAN = "run an install dry run of the project first: preview_install, or Preview plans on the project's adoption page"


def dry_runs(
    db: DbSession, org: Organization, project: Project, job_id: str | None = None
) -> list[tuple[Job, dict[str, Any]]]:
    """The project's finished install dry runs with their results, newest first; only the one named when `job_id` is given."""
    query = select(Job).where(
        Job.kind == JOB_KIND,
        Job.organization_id == org.id,
        Job.status == "done",
    )

    if job_id:
        jobs = list(db.scalars(query.where(Job.id == job_id)))
    else:
        jobs = list(db.scalars(query.order_by(Job.created_at.desc()).limit(LOOKBACK)))

    out = []

    for job in jobs:
        result = _loads(job.result)

        if _loads(job.payload).get("project_id") == project.id and result.get(
            "dry_run"
        ):
            out.append((job, result))

    return out


def latest_plan(
    db: DbSession, org: Organization, project: Project, job_id: str | None = None
) -> tuple[Job, dict[str, Any]]:
    """The newest finished install dry run of the project, or the one named."""
    found = dry_runs(db, org, project, job_id)

    if not found:
        raise NotFound(f"no finished install dry run of this project: {NO_PLAN}")

    return found[0]


def plan_of(
    db: DbSession,
    org: Organization,
    project: Project,
    app: App,
    job_id: str | None = None,
) -> dict[str, Any]:
    """The app's entry in a finished install dry run of the project: the one named, else the newest."""
    for _, result in dry_runs(db, org, project, job_id):
        for row in result.get("apps") or []:
            if row.get("app_id") == app.id:
                return row

    raise NotFound(f"no install plan for this app: {NO_PLAN}")


def _loads(raw: str | None) -> dict[str, Any]:
    try:
        data = json.loads(raw or "{}")
    except ValueError:
        return {}

    return data if isinstance(data, dict) else {}


class AdoptionPrompt:
    def __init__(self, db: DbSession) -> None:
        self.db = db
        self.rules = gitflow.current()
        self.tools: set[str] = set()

    def build(self, project: Project, app: App, result: dict[str, Any]) -> str:
        plan = result.get("plan")
        repo = repo_of(self.db, app, self.rules, "chore/0")
        title = (
            f"Update the platform settings of {app.name}"
            if _changes(plan)
            else f"Install the platform on {app.name}"
        )
        brief = Brief(title, self.rules)
        brief.goal(*self._goal(project, app, result, plan))
        brief.context(*self._context(brief))
        brief.facts("Repository", self._repository(repo, plan), keep=True)

        if plan:
            brief.facts("The platform's plan", self._plan(plan), keep=True)
            brief.facts("Warnings to resolve", self._warnings(plan))
            brief.section("Install it locally", self._local(plan, repo))
            brief.platform(self._steps(plan), "Bring it back through the platform")
            self._rules(brief, plan)
            self._verify(brief)
            self._checklist(brief, plan)
        else:
            brief.facts("Why there is no plan", self._why(result), keep=True)

        self.tools = brief.tools

        return brief.markdown()

    def _goal(
        self,
        project: Project,
        app: App,
        result: dict[str, Any],
        plan: dict[str, Any] | None,
    ) -> list[str]:
        scope = f"App `{app.name}`, project `{project.name}`."

        if not plan:
            return [
                f"Nothing to install on `{app.name}` from this run: it reads as `{result.get('state')}`. Stop here and report the reason below.",
                scope,
            ]

        warnings = plural(len(plan["warnings"]), "warning")
        files = plural(len(plan["created"]), "file")

        if _changes(plan):
            settings = plural(len(_changes(plan)), "setting")

            return [
                f"Update the platform settings of `{app.name}`: {settings} change in the [project] table of its `platform.toml`, {files} created, {warnings}.",
                scope,
                "",
                "Review the plan below, change those keys and add the files in a local checkout, check the result against the plan, and bring it back as one pull request through git-flow.",
            ]

        return [
            f"Install the platform on `{app.name}`: {files} created, {len(plan['kept'])} kept, {warnings}.",
            scope,
            "",
            "Review the plan below, run the installer in a local checkout, check what it wrote against the plan, and bring the result back as one pull request through git-flow.",
        ]

    def _context(self, brief: Brief) -> list[str]:
        return [
            "Action Platform manages a project made of apps (repositories), each with git-flow rules, releases and deployments. Installing the platform on an app adds `platform.toml`, the code quality config, CI files and `AGENTS.md`, and never overwrites a file the repository already has. A project install dry run computed the plan below on a fresh clone; nothing was written to the repository.",
            "",
            "- Created: files the install adds. Kept: files already in the repository, left untouched.",
            f"- A newer plan: {brief.tool('preview_install')} starts a dry run of the project (per-app `overrides` for type, language and ci), {brief.tool('job_status')} follows its job, {brief.tool('install_plan')} reads its plan and {brief.tool('adoption_prompt')} turns it into this brief again.",
            "- The same install can be opened as a pull request by the platform itself from the adoption page. This brief is for when you want to review and install locally, which matters most when the plan has warnings.",
        ]

    def _repository(self, repo: Any, plan: dict[str, Any] | None) -> list[str]:
        out = [f"- URL: {repo.url or 'unknown'}"]
        out.append(f"- Default branch: `{repo.default}`")

        if plan:
            out.append(f"- Install branch `{plan['branch']}` from `{plan['base']}`")

        return out

    def _plan(self, plan: dict[str, Any]) -> list[str]:
        detected = ", ".join(plan["detected_ci"]) or "none"
        version = plan["version"] or "0.0.0"
        source = f" (from {plan['version_source']})" if plan["version_source"] else ""
        out = [
            f"- Type: `{plan['type']}`",
            f"- Language: `{plan['language'] or 'none'}`",
            f"- CI: `{plan['ci']}` (already in the repository: {detected})",
            f"- Starting version: `{version}`{source}",
            "",
        ]

        if _changes(plan):
            out += [
                "Settings that change in the [project] table of `platform.toml`:",
                "",
                *[
                    f"- `{c['field']}`: `{c['from'] or 'none'}` → `{c['to'] or 'none'}`"
                    for c in _changes(plan)
                ],
                "",
            ]

        out += [
            "Files the install creates:",
            "",
            *[f"- `{f}`" for f in plan["created"]],
        ]

        if not plan["created"]:
            out.append("- none")

        out += ["", "Files kept as they are:", ""]
        out += [f"- `{f}`" for f in plan["kept"]] or ["- none"]

        return out

    def _warnings(self, plan: dict[str, Any]) -> list[str]:
        if not plan["warnings"]:
            return []

        return [
            "The plan carries these warnings. Read each one before you install; decide with the user when it is not obvious.",
            "",
            *[f"- {compact(redact(w), 400)}" for w in plan["warnings"]],
        ]

    def _command(self, plan: dict[str, Any], dry_run: bool) -> str:
        parts = ["action-platform install", f"--type {plan['type']}"]

        if plan["language"]:
            parts.append(f"--language {plan['language']}")

        parts.append(f"--ci {plan['ci']}")

        if plan["version"]:
            parts.append(f"--version {plan['version']}")

        if dry_run:
            parts.append("--dry-run")

        return " ".join(parts)

    def _local(self, plan: dict[str, Any], repo: Any) -> list[str]:
        changes = _changes(plan)
        edit = (
            [
                "In the [project] table of `platform.toml`, set "
                + ", ".join(f'`{c["field"]} = "{c["to"]}"`' for c in changes)
                + "; change no other key or table."
            ]
            if changes
            else []
        )
        staged = (
            "`platform.toml` and the created files" if changes else "the created files"
        )
        steps = [
            f"`git switch {plan['base']}` and pull it up to date, then `git switch -c {plan['branch']}`.",
            *edit,
            f"Preview: `{self._command(plan, True)}`. It prints what it would create and keep, and the warnings; it should match the plan above.",
            f"Install: `{self._command(plan, False)}`. It writes the files (never overwriting existing ones) and installs the git hooks into `.git/hooks`, which are not versioned.",
            "Read every created file. Resolve each warning above: a second CI next to an existing one, a version seed taken from a tag or changelog, a changelog style the release will respect. Remove files the repository does not want, change nothing else.",
            f"`git add` {staged} by name and commit once: `{_message(plan)}`. Push `{plan['branch']}` through the platform with `action-platform push` (or the `push_branch` tool): git-flow audited, never forced, recorded with who pushed.",
        ]
        out = [
            "With the `action-platform` CLI installed, in a clone of the repository:",
            "",
            *[f"{i}. {step}" for i, step in enumerate(steps, 1)],
        ]

        if plan["ci"] == "jenkins":
            out.append(
                f"{len(steps) + 1}. The installer keeps an existing `Jenkinsfile` and prints stages to add to it; add them by hand if the pipeline should run the platform's checks."
            )

        return out

    def _steps(self, plan: dict[str, Any]) -> list[tuple[str, str]]:
        return [
            (
                "push_branch",
                f"push `{plan['branch']}` from your checkout, the same as `action-platform push`; ask before calling",
            ),
            ("sync_app", "refresh the platform's clone of the repository"),
            (
                "checkout_branch",
                f"put the clone on `{plan['branch']}` once it is pushed",
            ),
            ("gitflow_audit", "check the branch and the commit against git-flow"),
            (
                "propose_pull_request",
                f"preview target (`{plan['base']}`), title and body; nothing is opened",
            ),
            (
                "open_pull_request",
                "open it after the user approved the preview",
            ),
        ]

    def _rules(self, brief: Brief, plan: dict[str, Any]) -> None:
        brief.gitflow(
            issue="Install the platform in one pull request per app; no other change rides along.",
            kinds=("chore",),
            purpose="the install",
            example=plan["branch"],
            base=f"Base branch of your branch and of the PR: `{plan['base']}`.",
            commit=f"The {'update' if _changes(plan) else 'install'} is `{_message(plan)}`",
            pr="Open the PR against the base branch, list the created files and the warnings you resolved in its description, and wait for CI to be green.",
        )

    def _verify(self, brief: Brief) -> None:
        brief.verification(
            "- Re-run the preview after the install: every file it lists must be kept, none created.",
            "- The pull request touches only the created files of the plan.",
            "- After the merge the app reads as installed on the project's adoption page.",
        )

    def _checklist(self, brief: Brief, plan: dict[str, Any]) -> None:
        brief.checklist(
            f"Branch `{plan['branch']}` from `{plan['base']}`.",
            "The preview matched the plan above.",
            "Every warning read and resolved or reported.",
            "Created files reviewed; none overwrote existing content.",
            f"One commit, `{_message(plan)}`; no attribution lines, no secrets.",
            "PR opened against the base branch, CI green.",
        )

    def _why(self, result: dict[str, Any]) -> list[str]:
        reason = compact(redact(result.get("reason") or ""), 400)

        return [
            f"- State: `{result.get('state')}`",
            *([f"- Reason: {reason}"] if reason else []),
        ]


def _changes(plan: dict[str, Any] | None) -> list[dict[str, str]]:
    return list((plan or {}).get("changes") or [])


def _message(plan: dict[str, Any]) -> str:
    return UPDATE_MESSAGE if _changes(plan) else MESSAGE
