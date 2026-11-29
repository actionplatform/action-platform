"""The app context prompt: an app's repository, branches, scopes, CI, git-flow rules, vulnerabilities, releases and deployments as one Markdown brief."""

from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session as DbSession

from action_platform.core.flow import gitflow
from app.core.db.models import App, Deployment, Project, Release, Scope
from app.schemas.ci import CiLink
from app.services.briefs import Brief, compact, day, plural, repo_of
from app.services.security.scan import deployed
from app.services.security.view import SecurityView

RECENT = 5
SEVERITIES = ("critical", "high", "medium", "low", "unknown")


class ContextPrompt:
    def __init__(self, db: DbSession) -> None:
        self.db = db
        self.rules = gitflow.current()
        self.brief: Brief | None = None
        self.tools: set[str] = set()

    def build(
        self,
        project: Project,
        app: App,
        meta: dict[str, Any],
        targets: list[Any],
        link: CiLink,
    ) -> str:
        brief = Brief(f"Work on {app.name}", self.rules)
        self.brief = brief
        repo = repo_of(self.db, app, self.rules)
        brief.goal(
            f'You are about to work on the app `{app.name}` of the project `{project.name}`, managed by Action Platform. This brief is what the platform knows about it today: where the code lives, how it is built and deployed, what runs where, and the rules every change follows. Read it fully, then start from "Where to start".',
        )
        brief.facts("App overview", self._overview(app, repo, meta), keep=True)
        brief.facts("Scopes and deploy targets", self._scopes(app, targets))
        brief.facts("CI", self._ci(link))
        brief.facts("Vulnerabilities", self._vulnerabilities(project, app))
        brief.facts("Recent releases", self._releases(app))
        brief.facts("Recent deployments", self._deployments(app))
        brief.gitflow(
            issue="One issue per change on the app's code host (or reference the platform issue if one exists). One branch and one pull request per issue; never mix concerns.",
            kinds=("feature", "bugfix"),
            purpose="new work or fixes",
            example="feature/123-short-slug",
            base=f"Base branch of your branch and of the PR: `{repo.base}`.",
            commit="For example `feat(api): add the endpoint (#123)` or `fix(web): keep the filter (#124)`",
            pr="Open the PR against the base branch, say what changed and why and how you tested it, and wait for CI to be green.",
            heading="Git-flow rules",
        )
        self._start(brief, app, repo.base)
        brief.checklist(
            "One issue and one branch, named `<kind>/<issue>-<slug>`, started from the base branch.",
            "Conventional Commits, one commit per concern, no attribution lines, no secrets.",
            "Lint, tests and build pass locally.",
            "gitflow audit passes before the pull request opens.",
            "PR opened against the base branch, CI green.",
        )
        self.tools = brief.tools

        return brief.markdown()

    def _overview(self, app: App, repo, meta: dict[str, Any]) -> list[str]:
        out = [
            f"- Repository: {repo.url or 'none registered; ask the platform for the URL'}",
            f"- Default branch: `{repo.default}`. Integration branch (base of your branch and PR): `{repo.base}`.",
        ]
        shape = [
            f"{label} `{meta[key]}`"
            for key, label in (
                ("language", "language"),
                ("type", "type"),
                ("template", "template"),
            )
            if meta.get(key)
        ]

        if shape:
            out.append(f"- Stack: {', '.join(shape)}.")

        out.append(f"- Last synced: {day(app.last_synced_at)}.")

        return out

    def _scopes(self, app: App, targets: list[Any]) -> list[str]:
        scopes = list(
            self.db.scalars(
                select(Scope).where(Scope.app_id == app.id).order_by(Scope.name)
            )
        )
        running = deployed(self.db, app.id)

        if not scopes and not targets:
            return [
                "The app declares no scope and no deploy target: it does not deploy."
            ]

        out = []

        for scope in scopes:
            version, tag = running.get(scope.name, (None, None))
            now = (
                f"runs `{tag or version}`"
                if version
                else "nothing deployed with success yet"
            )
            serving = ", ".join(
                f"`{t.name}`" for t in targets if scope.name in (t.stages or ())
            )
            out.append(
                f"- Scope `{scope.name}` ({scope.kind}, criticality {scope.criticality}): {now}"
                + (f"; deployed by {serving}" if serving else "")
                + "."
            )

        if scopes:
            out.append("")

        for t in targets:
            stages = ", ".join(f"`{s}`" for s in t.stages) or "no scope"
            out.append(
                f"- Deploy target `{t.name}`: kind `{t.kind}`, run by `{t.run_by}`, for {stages}."
            )

        return out

    def _ci(self, link: CiLink) -> list[str]:
        if link.kind == "none":
            return ["No CI is connected to the app."]

        job = f", job `{link.job}`" if link.job else ""

        return [f"- Runner: `{link.kind}`{job}."]

    def _vulnerabilities(self, project: Project, app: App) -> list[str]:
        view = SecurityView(self.db)
        items, ids = view.collect(project, [app])
        scanned = view.store.scans(ids)
        scanned_at = max((s.scanned_at for s in scanned.values()), default=None)

        if scanned_at is None:
            return ["Never scanned."]

        open_ = [
            i for i in items if i["accepted_risk"] is None and i["status"] == "open"
        ]
        by = ", ".join(
            f"{n} {s}"
            for s in SEVERITIES
            if (n := sum(1 for i in open_ if i["severity"] == s))
        )
        production = sum(1 for i in open_ if i["in_production"])
        fixable = sum(1 for i in open_ if i["fixed_in"] is not None)

        return [
            f"- Open: {plural(len(open_), 'vulnerability', 'vulnerabilities')}"
            + (f" ({by})" if by else "")
            + f"; {production} running in production, {fixable} with a fixed version. Last scan: {day(scanned_at)}.",
        ]

    def _releases(self, app: App) -> list[str]:
        rows = self.db.scalars(
            select(Release)
            .where(Release.app_id == app.id)
            .order_by(Release.published_at.desc().nullslast(), Release.synced_at.desc())
            .limit(RECENT)
        )

        return [
            f"- `{r.tag}`"
            + (f", {day(r.published_at)}" if r.published_at else "")
            + (", pre-release" if r.prerelease else "")
            + (f": {compact(r.name, 80)}" if r.name and r.name != r.tag else "")
            for r in rows
        ] or ["No release yet."]

    def _deployments(self, app: App) -> list[str]:
        rows = self.db.scalars(
            select(Deployment)
            .where(Deployment.app_id == app.id)
            .order_by(
                Deployment.started_at.desc().nullslast(), Deployment.synced_at.desc()
            )
            .limit(RECENT)
        )

        return [
            f"- `{d.version}` to `{d.stage or d.target}`: {d.status}, {day(d.started_at)}"
            for d in rows
        ] or ["No deployment yet."]

    def _start(self, brief: Brief, app: App, base: str) -> None:
        brief.platform(
            [
                (
                    "app_info",
                    "platform.toml, current branch, latest tag and whether the clone is clean",
                ),
                (
                    "sync_app",
                    "bring the platform's clone up to date before auditing or releasing",
                ),
                ("start_branch", f"create the git-flow branch from `{base}`"),
                (
                    "gitflow_audit",
                    "check the branch and its commits against the rules before a pull request",
                ),
                (
                    "commit_changes",
                    f"commit what {brief.tool('write_manifest')}, {brief.tool('set_cloud')} or {brief.tool('add_service')} changed in the platform's clone, optionally opening the pull request",
                ),
                (
                    "propose_pull_request",
                    f"preview the pull request; {brief.tool('open_pull_request')} opens it only after the user approves the preview",
                ),
                (
                    "release_readiness",
                    f"whether a release can reach a scope, before {brief.tool('deploy')}",
                ),
                ("list_deployments", "what was deployed and where"),
                ("get_app_ci", "the app's CI link and its latest runs"),
                ("project_security", "the project's vulnerabilities in full"),
            ],
            heading="Where to start",
        )
