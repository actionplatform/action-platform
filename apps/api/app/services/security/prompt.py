"""The fix prompt: the Security tab's open vulnerabilities as one self-contained Markdown brief any coding agent can follow."""

from __future__ import annotations

import json
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import datetime
from functools import cmp_to_key
from typing import Any

from sqlalchemy.orm import Session as DbSession

from action_platform.core.flow import gitflow
from action_platform.core.vulnerabilities.packages import compare
from app.core.db.models import App, AppSnapshot, Project, RegistryEntry
from app.core.errors import Invalid, NotFound
from app.services.security.scan import deployed
from app.services.security.view import SecurityView

FULL = 40
FILTERS = ("all", "prod", "fixable")
SEVERITIES = ("critical", "high", "medium", "low", "unknown")
OSV = "https://osv.dev/vulnerability/"
NODE = "npm"
PYTHON = "PyPI"
MANAGERS = {
    "package-lock.json": "npm",
    "pnpm-lock.yaml": "pnpm",
    "yarn.lock": "yarn",
    "poetry.lock": "poetry",
    "uv.lock": "uv",
}
SCOPES = {
    "runtime": "runtime dependency",
    "dev": "dev dependency only; it does not run in production",
    "unknown": "unknown; the lockfile does not say runtime or dev",
}
SECTIONS = (
    (
        "Go",
        "Go",
        (
            "- Direct or transitive: `go get <module>@v<fixed>` then `go mod tidy`; check with `go list -m all` or `go mod why -m <module>`.",
            "- `go.mod` and `go.sum` must both change; a `replace` directive can pin a module the parents do not allow.",
        ),
    ),
    (
        "crates.io",
        "Rust",
        (
            "- Transitive or compatible bump: `cargo update -p <crate> --precise <fixed>`; check with `cargo tree -i <crate>`.",
            "- Direct dependency: raise its requirement in `Cargo.toml`, then `cargo update -p <crate>`. `Cargo.lock` must change.",
        ),
    ),
    (
        "Packagist",
        "PHP",
        (
            '- Direct dependency: `composer require <vendor/pkg>:"^<fixed>"`.',
            "- Transitive dependency: `composer update <vendor/pkg> --with-dependencies`; check with `composer why <vendor/pkg>`. `composer.lock` must change.",
        ),
    ),
    (
        "RubyGems",
        "Ruby",
        (
            "- `bundle update <gem> --conservative` keeps the other gems where they are; check with `bundle info <gem>` and `bundle exec bundle-audit`.",
            "- A direct gem with a tight constraint: relax it in the `Gemfile` first. `Gemfile.lock` must change.",
        ),
    ),
    (
        "Maven",
        "Java (Maven)",
        (
            "- Raise the `<version>` (or the `<properties>` entry it uses) in `pom.xml`; for a transitive dependency, pin it in `<dependencyManagement>`.",
            "- Check with `mvn dependency:tree -Dincludes=<groupId>:<artifactId>`.",
        ),
    ),
    (
        "NuGet",
        ".NET",
        (
            "- Direct dependency: `dotnet add package <Id> --version <fixed>`; transitive: add it as a direct `PackageReference` at the fixed version.",
            "- Regenerate the lock with `dotnet restore --force-evaluate` and check with `dotnet list package --include-transitive`. `packages.lock.json` must change.",
        ),
    ),
    (
        "Hex",
        "Elixir",
        (
            "- `mix deps.update <dep>` (add `--all` only if a parent blocks it); raise the requirement in `mix.exs` first for a direct one.",
            "- Check with `mix deps.tree` and `mix hex.audit`. `mix.lock` must change.",
        ),
    ),
    (
        "SwiftURL",
        "Swift",
        (
            "- Raise the requirement in `Package.swift`, then `swift package update <package>`; check with `swift package show-dependencies`.",
            "- In Xcode: File > Packages > Update to Latest Package Versions. `Package.resolved` must change.",
        ),
    ),
)


@dataclass
class AppFacts:
    app: App
    url: str = ""
    base: str = ""
    default: str = ""
    lockfiles: list[str] = field(default_factory=list)
    running: dict[str, tuple[str, str | None]] = field(default_factory=dict)
    production: set[str] = field(default_factory=set)
    ecosystems: set[str] = field(default_factory=set)


@dataclass
class Bump:
    ecosystem: str
    package: str
    fixed_in: str | None
    items: list[dict[str, Any]]

    @property
    def lead(self) -> dict[str, Any]:
        return self.items[0]


def _list(raw: str | None) -> list[Any]:
    try:
        value = json.loads(raw or "[]")
    except ValueError:
        return []

    return value if isinstance(value, list) else []


def _day(moment: datetime | None) -> str:
    return moment.strftime("%Y-%m-%d %H:%M UTC") if moment else "never"


def _plural(n: int, one: str, many: str | None = None) -> str:
    return f"{n} {one if n == 1 else many or one + 's'}"


def _next_step(app: dict[str, Any]) -> str:
    scopes = ", ".join(app["deploy_to"]) or "every scope"

    if app["status"] == "released":
        return f"released in {app['release']}: deploy it to {scopes}"

    if app["status"] == "fix_merged":
        return f"fixed on the default branch: cut a release, then deploy it to {scopes}"

    return "fix it on the default branch"


def _scope_of(items: Sequence[dict[str, Any]]) -> str:
    scopes = {i["scope"] for i in items}

    if "runtime" in scopes:
        return "runtime"

    return "dev" if scopes == {"dev"} else "unknown"


def _compact(text: str, limit: int = 240) -> str:
    one = " ".join(text.split())

    return one if len(one) <= limit else one[: limit - 1].rstrip() + "…"


class FixPrompt:
    def __init__(self, db: DbSession) -> None:
        self.db = db
        self.view = SecurityView(db)
        self.rules = gitflow.current()

    def build(
        self,
        project: Project,
        apps: Sequence[App],
        filter: str = "all",
        vuln: str | None = None,
        app_id: str | None = None,
    ) -> str:
        if filter not in FILTERS:
            raise Invalid(f"filter is one of {', '.join(FILTERS)}")

        if app_id is not None:
            apps = [a for a in apps if a.id == app_id]

            if not apps:
                raise NotFound("app not found")

        items, ids = self.view.collect(project, apps)

        if vuln is not None:
            items = [i for i in items if vuln == i["id"] or vuln in i["aliases"]]

            if not items:
                raise NotFound("vulnerability not found")
        elif filter == "prod":
            items = [i for i in items if i["in_production"]]
        elif filter == "fixable":
            items = [i for i in items if i["fixed_in"] is not None]

        todo = [
            i for i in items if i["accepted_risk"] is None and i["status"] == "open"
        ]
        waiting = [
            i for i in items if i["accepted_risk"] is None and i["status"] != "open"
        ]
        accepted = [i for i in items if i["accepted_risk"] is not None]
        scans = self.view.store.scans(ids)
        scanned_at = max((s.scanned_at for s in scans.values()), default=None)
        facts = self._facts(
            apps, todo, {a: _list(s.lockfiles) for a, s in scans.items()}
        )
        lines: list[str] = []
        lines += self._goal(project, todo, facts, filter, vuln, app_id)
        lines += self._context(scanned_at)
        lines += self._apps(facts)
        lines += self._vulnerabilities(todo, facts)
        lines += self._waiting(waiting)
        lines += self._accepted(accepted)
        lines += self._how(todo, facts)
        lines += self._rules(facts)
        lines += self._verify()
        lines += self._checklist()

        return "\n".join(lines).rstrip() + "\n"

    def _facts(
        self,
        apps: Sequence[App],
        todo: list[dict[str, Any]],
        lockfiles: dict[str, list[str]],
    ) -> dict[str, AppFacts]:
        affected = {a["app_id"] for i in todo for a in i["apps"]}
        production = self.view.production_scopes(apps)
        out: dict[str, AppFacts] = {}

        for app in sorted(apps, key=lambda a: a.name.lower()):
            if app.id not in affected:
                continue

            entry = self.db.get(RegistryEntry, app.registry_id)
            snapshot = self.db.get(AppSnapshot, app.registry_id)
            branches = (
                {
                    b.get("name")
                    for b in (json.loads(snapshot.data).get("branches") or [])
                    if isinstance(b, dict)
                }
                if snapshot
                else set()
            )
            default = (entry.default_branch if entry else "") or "main"
            base = next(
                iter(
                    self.rules.allowed_targets(
                        "bugfix/0", default, "develop" in branches
                    )
                ),
                default,
            )
            out[app.id] = AppFacts(
                app=app,
                url=entry.url if entry else "",
                base=base,
                default=default,
                lockfiles=lockfiles.get(app.id, []),
                running=deployed(self.db, app.id),
                production=production.get(app.id, set()),
                ecosystems={
                    i["ecosystem"]
                    for i in todo
                    if any(a["app_id"] == app.id for a in i["apps"])
                },
            )

        return out

    def _goal(
        self,
        project: Project,
        todo: list[dict[str, Any]],
        facts: dict[str, AppFacts],
        filter: str,
        vuln: str | None,
        app_id: str | None,
    ) -> list[str]:
        counts = {s: sum(1 for i in todo if i["severity"] == s) for s in SEVERITIES}
        by = ", ".join(f"{n} {s}" for s, n in counts.items() if n) or "none"
        scope = (
            f"vulnerability {vuln}"
            if vuln
            else {
                "all": "all open vulnerabilities",
                "prod": "open vulnerabilities running in production",
                "fixable": "open vulnerabilities that have a fixed version",
            }[filter]
        )

        if app_id and facts:
            scope += f", app {next(iter(facts.values())).app.name}"

        names = ", ".join(f"`{f.app.name}`" for f in facts.values()) or "none"
        out = [
            f"# Fix the security vulnerabilities of {project.name}",
            "",
            "## Goal",
            "",
            f"Fix {_plural(len(todo), 'vulnerability', 'vulnerabilities')} ({by}) in {_plural(len(facts), 'app')}: {names}.",
            f"Scope: {scope}. Project: `{project.name}`.",
            "",
            "Work app by app. For each app: one issue, one branch, one pull request that bumps the vulnerable dependencies to the fixed versions listed below, with lint, tests and build green.",
            "",
        ]

        if not todo:
            out[4:4] = ["Nothing to fix for this scope: stop here.", ""]

        return out

    def _context(self, scanned_at: datetime | None) -> list[str]:
        return [
            "## Context",
            "",
            "Action Platform manages a project made of apps (repositories), each with git-flow rules, releases and deployments to scopes (environments such as dev, staging, prod). Its Security tab scans the lockfiles of every app, on the default branch and in the release each scope runs, against OSV.dev, and lists open vulnerabilities. This brief is generated from that list.",
            "",
            f"- Data source: OSV.dev. Last scan: {_day(scanned_at)}.",
            "- In production: the vulnerable package version is a runtime dependency in the release a production scope currently runs. Fix first.",
            "- Scope: runtime (the app ships it), dev (only devDependencies or a development group pulls it in: it never runs in production, fix it after the runtime ones) or unknown (the lockfile does not say).",
            "- Fix available: OSV publishes a version that is not affected. Without one, nothing can be bumped.",
            "- Direct: the app declares the package itself; bump it in the manifest. Transitive: another dependency pulls it in; the dependency path shows who.",
            "- Severity comes from the advisory (critical, high, medium, low); CVSS is the 0-10 score when published. Fix in that order, production first.",
            "- Versions: the same vulnerability may exist in several versions; fix every installed version.",
            "",
        ]

    def _apps(self, facts: dict[str, AppFacts]) -> list[str]:
        out = ["## Apps", ""]

        for f in facts.values():
            out.append(f"### {f.app.name}")
            out.append(f"- Repository: {f.url or 'ask the platform for the URL'}")
            out.append(
                f"- Default branch: `{f.default}`. Integration branch (base of your branch and PR): `{f.base}`."
            )
            out.append(
                f"- Ecosystems: {', '.join(sorted(f.ecosystems))}. Lockfiles read: "
                + (", ".join(f"`{p}`" for p in f.lockfiles) or "see the repository")
                + "."
            )

            if f.running:
                runs = ", ".join(
                    f"{scope} runs {version}"
                    + (" (production)" if scope in f.production else "")
                    for scope, (version, _) in sorted(f.running.items())
                )
                out.append(f"- Running: {runs}.")

            out.append("")

        return out

    def _vulnerabilities(
        self, todo: list[dict[str, Any]], facts: dict[str, AppFacts]
    ) -> list[str]:
        out = ["## Vulnerabilities to fix (fix first, in this order)", ""]

        if not todo:
            return out + ["None.", ""]

        if len(todo) <= FULL:
            for n, item in enumerate(todo, 1):
                out += self._one(n, item, facts)

            return out

        bumps = self._bumps(todo)
        shown: list[Bump] = []
        covered = 0

        for bump in bumps:
            if shown and covered + len(bump.items) > FULL:
                break

            shown.append(bump)
            covered += len(bump.items)

        out.append(
            f"{len(todo)} vulnerabilities in {len(bumps)} packages: one bump fixes every CVE of a package. The first {len(shown)} packages ({covered} vulnerabilities) are in full, the rest in a table."
        )
        out.append("")

        for n, bump in enumerate(shown, 1):
            out += self._package(n, bump, facts)

        rest = bumps[len(shown) :]

        if rest:
            out += [
                "### Remaining packages",
                "",
                "| Package | Ecosystem | Scope | Fix | Severity | Vulnerabilities |",
                "|---|---|---|---|---|---|",
            ]

            for bump in rest:
                ids = ", ".join(i["id"] for i in bump.items)
                out.append(
                    f"| {bump.package} | {bump.ecosystem} | {_scope_of(bump.items)} | {bump.fixed_in or 'none'} | {bump.lead['severity']} | {ids} |"
                )

            out.append("")

        return out

    def _bumps(self, todo: list[dict[str, Any]]) -> list[Bump]:
        grouped: dict[tuple[str, str], Bump] = {}

        for item in todo:
            key = (item["ecosystem"], item["package"])
            bump = grouped.setdefault(
                key, Bump(item["ecosystem"], item["package"], None, [])
            )
            bump.items.append(item)

        for bump in grouped.values():
            fixes = [i["fixed_in"] for i in bump.items if i["fixed_in"]]
            bump.fixed_in = max(fixes, key=cmp_to_key(compare)) if fixes else None

        order = {i["id"]: n for n, i in enumerate(todo)}

        return sorted(
            grouped.values(), key=lambda b: min(order[i["id"]] for i in b.items)
        )

    def _where(self, item: dict[str, Any], facts: dict[str, AppFacts]) -> list[str]:
        out = []

        for a in item["apps"]:
            f = facts.get(a["app_id"])
            runs = []

            for ref in a["refs"]:
                if ref["kind"] == "branch":
                    runs.append(f"branch `{ref['name']}`")
                else:
                    label = f"{ref['name']} {ref.get('version') or ''}".strip()
                    prod = f and ref["name"] in f.production
                    runs.append(label + (" (production)" if prod else ""))

            path = " → ".join(a["path"]) if a["path"] else ""
            how = (
                "direct"
                if item["direct"] and len(a["path"]) <= 1
                else (f"transitive via {path}" if path else "transitive")
            )
            pr = (
                f"; open PR #{a['fix_pr']['number']} {a['fix_pr']['url']}"
                if a["fix_pr"]
                else ""
            )
            step = "" if a["status"] == "open" else f"; already {_next_step(a)}"
            out.append(f"  - {a['name']}: {how}; found in {', '.join(runs)}{pr}{step}")

        return out

    @staticmethod
    def _scope(items: Sequence[dict[str, Any]]) -> str:
        return f"- Scope: {SCOPES[_scope_of(items)]}"

    def _one(
        self, n: int, item: dict[str, Any], facts: dict[str, AppFacts]
    ) -> list[str]:
        cvss = f", CVSS {item['cvss']}" if item["cvss"] is not None else ""
        out = [
            f"### {n}. {item['id']}: {item['package']} ({item['ecosystem']}), {item['severity']}{cvss}"
        ]

        if item["aliases"]:
            out.append(f"- Also known as: {', '.join(item['aliases'])}")

        out.append(f"- Installed: {', '.join(item['versions'])}")
        out.append(
            f"- Fixed in: {item['fixed_in']}"
            if item["fixed_in"]
            else "- Fixed in: no fixed version published"
        )
        out.append(self._scope([item]))
        out.append("- Where:")
        out += self._where(item, facts)

        if item["in_production"]:
            out.append("- Runs in production: yes")

        if item["summary"]:
            out.append(f"- Summary: {_compact(item['summary'])}")

        links = [f"{OSV}{item['id']}"]
        links += [r for r in item["references"] if r not in links][:3]
        out += [f"- Reference: {r}" for r in links]
        out.append(f"- Action: {self._action(item)}")
        out.append("")

        return out

    def _action(self, item: dict[str, Any]) -> str:
        if item["fixed_in"] is None:
            return f"no fixed version exists. Do not guess: recommend accepting the risk in the platform or replacing `{item['package']}`, and say so in the PR or issue."

        return f"bump `{item['package']}` to {item['fixed_in']} or later" + (
            "." if item["direct"] else " (override the transitive pin)."
        )

    def _package(self, n: int, bump: Bump, facts: dict[str, AppFacts]) -> list[str]:
        lead = bump.lead
        versions = sorted({v for i in bump.items for v in i["versions"]})
        out = [
            f"### {n}. {bump.package} ({bump.ecosystem}), {lead['severity']}, {len(bump.items)} vulnerabilities",
            f"- Installed: {', '.join(versions)}",
            f"- Fixed in: {bump.fixed_in}"
            if bump.fixed_in
            else "- Fixed in: no fixed version published for some or all of them",
            self._scope(bump.items),
            "- Where:",
        ]
        out += self._where(lead, facts)

        if any(i["in_production"] for i in bump.items):
            out.append("- Runs in production: yes")

        for item in bump.items:
            cvss = f", CVSS {item['cvss']}" if item["cvss"] is not None else ""
            fix = f"fixed in {item['fixed_in']}" if item["fixed_in"] else "no fix"
            aka = f" ({', '.join(item['aliases'])})" if item["aliases"] else ""
            out.append(
                f"- {item['id']}{aka}, {item['severity']}{cvss}, {fix}: {_compact(item['summary'], 140)} {OSV}{item['id']}"
            )

        out.append(f"- Action: {self._action(lead)}")
        out.append("")

        return out

    def _waiting(self, waiting: list[dict[str, Any]]) -> list[str]:
        if not waiting:
            return []

        out = [
            "## Fixed in code, not deployed yet (do not change code)",
            "",
            "The default branch no longer has these, but a scope still runs a vulnerable release. They count as fixed only once a release with the fix runs in every scope listed. Do not bump anything for them: release and deploy, through the platform.",
            "",
        ]

        for item in waiting:
            steps = "; ".join(
                f"{a['name']}: {_next_step(a)}"
                for a in item["apps"]
                if a["status"] != "fixed"
            )
            out.append(
                f"- {item['id']} ({item['package']}, {item['severity']}): {steps}"
            )

        out.append("")

        return out

    def _accepted(self, accepted: list[dict[str, Any]]) -> list[str]:
        if not accepted:
            return []

        out = [
            "## Accepted risks (do not change)",
            "",
            "The project decided to live with these. Do not touch them and do not open work for them.",
            "",
        ]

        for item in accepted:
            risk = item["accepted_risk"]
            until = f", until {risk['until']}" if risk["until"] else ""
            out.append(
                f"- {item['id']} ({item['package']}, {item['severity']}): {_compact(risk['reason'], 160)}{until}"
            )

        out.append("")

        return out

    def _how(self, todo: list[dict[str, Any]], facts: dict[str, AppFacts]) -> list[str]:
        ecosystems = {i["ecosystem"] for i in todo}
        locks = {
            MANAGERS[name]
            for f in facts.values()
            for p in f.lockfiles
            if (name := p.rsplit("/", 1)[-1]) in MANAGERS
        }
        out = [
            "## How to fix",
            "",
            "General: change the smallest thing that removes the vulnerability. Stay inside the semver-compatible range when you can. Never bump a major version silently: if the fix needs one, say so in the PR description and check the changelog for breaking changes. Regenerate the lockfile with the package manager, never edit it by hand. Re-read the lockfile afterwards: every installed copy of the package must be at the fixed version or later.",
            "",
        ]

        if NODE in ecosystems:
            out += ["### npm, pnpm, yarn", ""]
            pick = locks & {"npm", "pnpm", "yarn"}
            out += [
                "- Direct dependency: raise its range in `package.json` to the fixed version, then reinstall.",
                "- Transitive dependency: first bump the direct dependency that pulls it in. If no release of that parent fixes it, pin the child: `overrides` in `package.json` (npm), `pnpm.overrides` (pnpm) or `resolutions` (yarn).",
            ]

            for manager, cmd in (
                (
                    "npm",
                    "`npm install <pkg>@<fixed>` or `npm update <pkg>`; check with `npm ls <pkg>`",
                ),
                ("pnpm", "`pnpm update <pkg>@<fixed>`; check with `pnpm why <pkg>`"),
                (
                    "yarn",
                    "`yarn up <pkg>@<fixed>` (v2+) or `yarn upgrade <pkg>@<fixed>` (v1); check with `yarn why <pkg>`",
                ),
            ):
                if not pick or manager in pick:
                    out.append(f"- {manager}: {cmd}.")

            out.append("")

        if PYTHON in ecosystems:
            out += ["### Python", ""]
            pick = locks & {"poetry", "uv"}
            out += [
                "- Direct dependency: raise the constraint in `pyproject.toml` (or the line in `requirements*.txt`) to the fixed version.",
                "- Transitive dependency: upgrade just that package in the lock, or add a constraint on it if the parent allows it.",
            ]

            for manager, cmd in (
                (
                    "poetry",
                    '`poetry update <pkg>` (or `poetry add "<pkg>>=<fixed>"` for a direct one); `poetry.lock` must change',
                ),
                ("uv", "`uv lock --upgrade-package <pkg>` then `uv sync`"),
            ):
                if not pick or manager in pick:
                    out.append(f"- {manager}: {cmd}.")

            out.append(
                "- requirements files: edit the pinned version, then `pip install -r <file>` in a clean environment to check it resolves."
            )
            out.append("")

        for ecosystem, title, lines in SECTIONS:
            if ecosystem in ecosystems:
                out += [f"### {title}", "", *lines, ""]

        return out

    def _rules(self, facts: dict[str, AppFacts]) -> list[str]:
        rules = self.rules
        protected = ", ".join(f"`{b}`" for b in sorted(rules.protected))
        kinds = [k for k in ("bugfix", "chore") if k in rules.kinds]
        kind = " or ".join(f"`{k}`" for k in kinds) or "`bugfix`"
        types = ", ".join(sorted(rules.types))
        bases = ", ".join(f"`{f.app.name}`: `{f.base}`" for f in facts.values())

        return [
            "## Rules you must follow",
            "",
            "These are the platform's git-flow rules. They apply to every change, whatever the tool you run on.",
            "",
            "- One issue per app on its GitHub or GitLab repository (or reference the platform issue if one exists). One branch and one pull request per app; never mix apps or concerns.",
            f"- Branch name `<kind>/<issue>-<slug>` with kind {kind} for dependency fixes, for example `bugfix/123-bump-axios`. Allowed kinds: {', '.join(sorted(rules.kinds))}.",
            f"- Base branch of your branch and of the PR, per app: {bases or 'the integration branch of the app'}.",
            f"- Never commit directly to {protected}. Work on your branch and open a pull request.",
            f"- Conventional Commits: `type(scope): description`, type one of {types}. Dependency fixes use `fix(deps): bump axios to 1.21.0 (CVE-2026-31201)`; one commit per concern.",
            "- No attribution lines: no `Co-authored-by`, no `Generated with`, no tool signature in commits, PR titles or PR bodies.",
            "- Read and obey the repository's `AGENTS.md` and `CLAUDE.md` if they exist; they win over this brief where they are stricter.",
            "- Before opening the PR run the repository's lint, tests and build, using the commands its docs or CI define. Fix what your change breaks; do not skip or weaken tests.",
            "- Open the PR against the base branch, list every vulnerability id fixed and every major bump in its description, and wait for CI to be green.",
            "- Never print, log or commit secrets, tokens or `.env` files.",
            "",
        ]

    def _verify(self) -> list[str]:
        return [
            "## Verification",
            "",
            "- After the PR is merged, re-scan: press Scan now in the project's Security tab, or call the `scan_project_security` tool of the `action-platform` MCP server.",
            "- A vulnerability leaves the list only when a release that contains the fix runs in every scope that ran a vulnerable version. After the merge it shows as fix merged (cut a release), then released (deploy that release to each scope listed); the scan after each deploy marks it fixed.",
            "- If the vulnerability stays after a scan, the lockfile still resolves an affected version: look for a second copy of the package or a parent that pins it.",
            "",
        ]

    def _checklist(self) -> list[str]:
        return [
            "## Final checklist",
            "",
            "- [ ] One issue and one branch per app, named `<kind>/<issue>-<slug>`.",
            "- [ ] Every listed package bumped to the fixed version or later; lockfile regenerated.",
            "- [ ] No major bump without a note in the PR.",
            "- [ ] Lint, tests and build pass locally.",
            "- [ ] Conventional Commits, no attribution lines, no secrets.",
            "- [ ] PR opened against the integration branch, CI green.",
            "- [ ] Packages with no fix reported for a decision, not guessed.",
            "- [ ] Re-scan after merge shows the vulnerabilities gone.",
            "",
        ]
