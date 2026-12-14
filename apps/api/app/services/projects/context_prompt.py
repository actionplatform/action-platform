"""The project context brief: every app in reach, how they relate, what runs where, open vulnerabilities and recent activity as one Markdown brief any coding agent starts from."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Any

from action_platform.core.exception import ConfigError
from action_platform.core.flow import gitflow
from action_platform.core.targets import parse_targets
from app.core.db import DbSession
from app.core.db.models import App, Project
from app.modules.context import ContextService, Owner
from app.repositories.configuration.config_store import ConfigStore
from app.repositories.scopes.store import ScopeStore
from app.services.briefs import Brief, compact, day, plural, repo_of
from app.services.insights import InsightsService
from app.services.security.scan import deployed
from app.services.security.view import SecurityView

EVENTS = 10
LEVELS = ("critical", "high", "medium", "low")


@dataclass
class Target:
    name: str
    kind: str
    run_by: str
    stages: tuple[str, ...]


@dataclass
class AppFacts:
    app: App
    meta: dict[str, str] = field(default_factory=dict)
    url: str = ""
    default: str = ""
    base: str = ""
    scopes: list[tuple[str, str, str]] = field(default_factory=list)
    targets: list[Target] = field(default_factory=list)
    running: dict[str, tuple[str, str | None]] = field(default_factory=dict)
    security: dict[str, Any] = field(default_factory=dict)


class ProjectContext:
    def __init__(self, db: DbSession, configs: ConfigStore) -> None:
        self.db = db
        self.configs = configs
        self.rules = gitflow.current()
        self.tools: set[str] = set()

    def build(self, project: Project, apps: Sequence[App]) -> str:
        brief = Brief(f"Project {project.name}: context", self.rules)
        facts = self._facts(apps)
        events = InsightsService(self.db).project_events(project, apps, EVENTS)
        self._goal(brief, project, facts)
        self._overview(brief, project, facts)
        brief.facts(
            "Team context",
            ContextService(self.db).brief(
                Owner(project.organization_id, project_id=project.id)
            ),
        )
        brief.facts("Apps", self._apps(facts))
        brief.facts("How the apps relate", self._relations(facts))
        brief.facts("What runs where", self._running(facts))
        brief.facts("Open vulnerabilities", self._security(brief, facts))
        brief.facts("Recent activity", self._activity(events))
        self._start(brief, project)
        self._rules(brief, facts)
        brief.checklist(
            "Read the apps, what runs where and the open vulnerabilities before changing anything.",
            "One issue, one branch and one pull request per app, named `<kind>/<issue>-<slug>`.",
            "Branch from the app's integration branch, never from or onto a protected branch.",
            "Lint, tests and build pass locally.",
            "Conventional Commits, no attribution lines, no secrets.",
            "Release and deploy only after the user approved the dry run.",
        )
        self.tools = brief.tools

        return brief.markdown()

    def _facts(self, apps: Sequence[App]) -> list[AppFacts]:
        scopes = ScopeStore(self.db)
        security = {
            row["app_id"]: row for row in SecurityView(self.db).apps(apps)["items"]
        }
        out = []

        for app in sorted(apps, key=lambda a: a.name.lower()):
            data = self.configs.get(app.registry_id) or {}
            repo = repo_of(self.db, app, self.rules)
            project = data.get("project") or {}
            facts = AppFacts(
                app=app,
                meta={
                    key: str(project[key])
                    for key in ("type", "language", "stack", "template")
                    if project.get(key)
                },
                url=repo.url,
                default=repo.default,
                base=repo.base,
                scopes=[
                    (s.name, s.kind, s.criticality) for s in scopes.for_app(app.id)
                ],
                targets=_targets(data.get("deploy") or {}),
                running=deployed(self.db, app.id),
                security=security.get(app.id, {}),
            )
            out.append(facts)

        return out

    def _goal(self, brief: Brief, project: Project, facts: list[AppFacts]) -> None:
        brief.goal(
            f"Work on the project `{project.name}` with the whole picture in hand: what its apps are, how they relate, what runs where, what is vulnerable and what changed lately. This brief is a snapshot of the platform's data{'.' if facts else ', and the project has no app in your reach yet.'}",
            "",
            "It does not ask for a change by itself; use it as the starting context of whatever you are asked to do next.",
        )

    def _overview(self, brief: Brief, project: Project, facts: list[AppFacts]) -> None:
        lines = [f"- Project: `{project.name}` (id `{project.id}`)."]

        if project.description:
            lines.append(f"- Description: {compact(project.description)}")

        scopes = {name for f in facts for name, _, _ in f.scopes}
        lines.append(
            f"- {plural(len(facts), 'app')} in your reach, {plural(len(scopes), 'distinct scope')}."
        )
        brief.context(*lines)

    def _apps(self, facts: list[AppFacts]) -> list[str]:
        lines: list[str] = []

        for f in facts:
            kind = " · ".join(f"{k} {v}" for k, v in f.meta.items()) or "not read yet"
            lines += [f"### `{f.app.name}`", ""]
            lines.append(f"- Id: `{f.app.registry_id}`")
            lines.append(f"- Type and stack: {kind}")
            lines.append(f"- Repository: {f.url or 'none known'}")
            lines.append(
                f"- Default branch `{f.default}`; integration branch (base of your branch and PR): `{f.base}`"
            )
            lines.append(
                "- Scopes: "
                + (
                    ", ".join(f"`{n}` ({k}, {c})" for n, k, c in f.scopes)
                    or "none declared"
                )
            )
            lines.append(
                "- Deploy targets: "
                + (
                    "; ".join(
                        f"`{t.name}` ({t.kind}, run by {t.run_by}, "
                        f"{'scopes ' + ', '.join(t.stages) if t.stages else 'every scope'})"
                        for t in f.targets
                    )
                    or "none configured"
                )
            )
            lines.append("")

        return lines

    def _relations(self, facts: list[AppFacts]) -> list[str]:
        targets: dict[str, list[str]] = {}
        scopes: dict[str, list[str]] = {}

        for f in facts:
            for kind in sorted({t.kind for t in f.targets}):
                targets.setdefault(kind, []).append(f.app.name)

            for name in sorted({n for n, _, _ in f.scopes}):
                scopes.setdefault(name, []).append(f.app.name)

        lines = [
            f"- Deploy target `{kind}` is shared by {', '.join(f'`{n}`' for n in names)}."
            for kind, names in sorted(targets.items())
            if len(names) > 1
        ]
        lines += [
            f"- Scope `{name}` exists in {', '.join(f'`{n}`' for n in names)}."
            for name, names in sorted(scopes.items())
            if len(names) > 1
        ]

        if len(facts) > 1 and not lines:
            lines.append(
                "- The apps share no deploy target kind and no scope name; they are independent."
            )

        if lines:
            lines.append(
                "- Apps are separate repositories: a change that spans apps is one issue, one branch and one pull request per app."
            )

        return lines

    def _running(self, facts: list[AppFacts]) -> list[str]:
        rows = [
            (scope, f.app.name, version, tag)
            for f in facts
            for scope, (version, tag) in sorted(f.running.items())
        ]

        if not rows:
            return ["Nothing was deployed to any scope yet."] if facts else []

        lines = ["| Scope | App | Version | Release tag |", "| --- | --- | --- | --- |"]
        lines += [
            f"| `{scope}` | `{app}` | {version} | {f'`{tag}`' if tag else '-'} |"
            for scope, app, version, tag in sorted(rows)
        ]
        idle = [f.app.name for f in facts if not f.running]

        if idle:
            lines += ["", f"Never deployed: {', '.join(f'`{n}`' for n in idle)}."]

        return lines

    def _security(self, brief: Brief, facts: list[AppFacts]) -> list[str]:
        lines = []

        for f in facts:
            row = f.security

            if not row or row.get("scanned_at") is None and not row.get("error"):
                lines.append(f"- `{f.app.name}`: never scanned.")
                continue

            if row.get("error"):
                lines.append(
                    f"- `{f.app.name}`: the last scan failed ({day(row['scanned_at'])})."
                )
                continue

            counts = [f"{row[level]} {level}" for level in LEVELS if row.get(level)]
            prod = row.get("production")
            where = (
                f"; production is `{prod['scope']}` running {prod['version']}"
                if prod
                else ""
            )
            lines.append(
                f"- `{f.app.name}`: "
                f"{', '.join(counts) if counts else 'no open vulnerability'} "
                f"(scanned {day(row['scanned_at'])}){where}."
            )

        if lines:
            lines += [
                "",
                f"Details and the fix brief: {brief.tool('security_list')} and {brief.tool('security_prompt')}.",
            ]

        return lines

    def _activity(self, events: list[dict[str, Any]]) -> list[str]:
        lines = []

        for e in events:
            tail = " · ".join(x for x in (e.get("status"), e.get("detail")) if x)
            lines.append(
                f"- {day(e.get('at'))} `{e['app']}` {e['kind'].replace('_', ' ')}: {compact(e['title'], 120)}{f' ({compact(tail, 80)})' if tail else ''}"
            )

        return lines

    def _start(self, brief: Brief, project: Project) -> None:
        brief.platform(
            [
                (
                    "organizations_whoami",
                    "who you act as and what the role and token allow; call it first when unsure",
                ),
                ("apps_list", f"the apps of `{project.name}` with their ids"),
                ("apps_get", "one app's configuration and state"),
                ("scopes_list", "the scopes of an app"),
                ("deployments_list", "what was deployed, where and when"),
                ("security_list", "the project's open vulnerabilities, fix first"),
                ("security_prompt", "the brief that fixes them"),
                ("branches_start", "begin a git-flow branch for a change"),
                ("branches_audit", "check a branch before opening its pull request"),
                ("releases_readiness", "whether a release can reach a scope"),
            ],
            heading="Where to start",
        )

    def _rules(self, brief: Brief, facts: list[AppFacts]) -> None:
        bases = ", ".join(f"`{f.app.name}`: `{f.base}`" for f in facts)
        brief.gitflow(
            issue="One issue per change, on the app's repository. One branch and one pull request per app; never mix apps or concerns.",
            kinds=("feature", "bugfix", "chore"),
            purpose="what the change is (new work, a fix, upkeep)",
            example="feature/123-short-slug",
            base=f"Base branch of your branch and of the PR, per app: {bases or 'the integration branch of the app'}.",
            commit="For example `feat(api): add the endpoint (#123)`",
            pr="Open the PR against the base branch, link the issue and wait for CI to be green.",
        )


def _targets(deploy: dict[str, Any]) -> list[Target]:
    try:
        return [
            Target(s.name, s.kind, s.run_by, tuple(s.stages))
            for s in parse_targets(deploy)
        ]
    except ConfigError:
        return []
