"""The fix prompt: the Security tab's open vulnerabilities as one self-contained Markdown brief any coding agent can follow."""

from __future__ import annotations

import json
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import datetime
from functools import cmp_to_key
from typing import Any

from action_platform.core.flow import gitflow
from action_platform.core.vulnerabilities.engines import dropped
from action_platform.core.vulnerabilities.packages import compare, major_line
from action_platform.core.vulnerabilities.toolchain import Toolchain
from app.core.db import DbSession
from app.core.db.models import App, Project
from app.core.errors import Invalid, NotFound
from app.services.briefs import Brief, compact, day, plural, repo_of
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
TOOL_NAMES = {"node": "Node", "python": "Python"}
LOCK_COMMANDS = {
    "npm": "npx --yes npm@{version} install --package-lock-only",
    "pnpm": "npx --yes pnpm@{version} install --lockfile-only",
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
    toolchains: list[Toolchain] = field(default_factory=list)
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


def _managers_at(root: str, lockfiles: Sequence[str]) -> list[str]:
    folder = root.strip("/")
    found = []

    for path in lockfiles:
        where, _, name = path.rpartition("/")

        if where == folder and name in MANAGERS and MANAGERS[name] not in found:
            found.append(MANAGERS[name])

    return found


def _toolchain_lines(f: AppFacts) -> list[str]:
    out: list[str] = []

    for chain in f.toolchains:
        managers = _managers_at(chain.root, f.lockfiles)
        label = f" (`{chain.root}`)" if chain.root else ""
        parts = []

        for name in ("node", "python"):
            tool = chain.tool(name)

            if tool is not None:
                parts.append(
                    f"{TOOL_NAMES[name]} {', '.join(tool.versions)} (from `{tool.source}`)"
                )

        pinned = [
            (name, tool)
            for name in managers
            if (tool := chain.manager(name)) is not None
        ]
        parts += [
            f"{name} {', '.join(tool.versions)} ({tool.source if tool.source.startswith('the ') else f'from `{tool.source}`'})"
            for name, tool in pinned
        ]

        if chain.engines:
            parts.append(
                "engines "
                + ", ".join(f"{k} `{v}`" for k, v in sorted(chain.engines.items()))
            )

        if not parts:
            continue

        out.append(f"- Toolchain{label}: {'; '.join(parts)}.")

        for name, tool in pinned:
            version = tool.versions[0]
            command = LOCK_COMMANDS.get(name)
            how = f": `{command.format(version=version)}`" if command else ""
            out.append(
                f"- Regenerate `{name}` lockfiles{label} with {name} {version}, the version CI runs, never a newer one{how}. A lockfile a newer {name} writes can fail CI's install (npm 10.8.2 rejected one written by npm 11: `npm ci` EUSAGE)."
            )

    return out


def _line(version: str) -> str:
    line = major_line(version)

    return ".".join(map(str, line)) + ".x"


def per_version(items: Sequence[dict[str, Any]]) -> list[tuple[str, str | None]]:
    """Each installed version and the version that fixes every listed vulnerability of it."""
    found: dict[str, str | None] = {}
    missing: set[str] = set()

    for item in items:
        for installed, fix in (item.get("fixes") or {}).items():
            if fix is None:
                missing.add(installed)
                continue

            known = found.get(installed)
            found[installed] = (
                fix if known is None or compare(fix, known) > 0 else known
            )

    for installed in missing:
        found.setdefault(installed, None)

    by_version = cmp_to_key(compare)

    return sorted(found.items(), key=lambda pair: by_version(pair[0]))


def _split(pairs: list[tuple[str, str | None]]) -> bool:
    """Whether one fixed version for every copy would hide a fix inside an installed major line."""
    targets = {fix for _, fix in pairs if fix}

    return len(targets) > 1 or any(
        fix and major_line(fix) != major_line(installed) for installed, fix in pairs
    )


def _pair(installed: str, fix: str | None) -> str:
    if fix is None:
        return f"{installed} → no fixed version"

    if major_line(fix) == major_line(installed):
        return f"{installed} → {fix} (same major line)"

    return (
        f"{installed} → {fix} (new major: OSV lists no fix inside {_line(installed)})"
    )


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
            apps,
            todo,
            {a: _list(s.lockfiles) for a, s in scans.items()},
            {a: self.view.store.toolchains(s) for a, s in scans.items()},
        )
        brief = Brief(f"Fix the security vulnerabilities of {project.name}", self.rules)
        brief.goal(*self._goal(project, todo, facts, filter, vuln, app_id))
        brief.context(*self._context(scanned_at))
        brief.facts("Apps", self._apps(facts), keep=True)
        brief.facts(
            "Vulnerabilities to fix (fix first, in this order)",
            self._vulnerabilities(todo, facts),
        )
        brief.facts(
            "Fixed in code, not deployed yet (do not change code)",
            self._waiting(waiting),
        )
        brief.facts("Accepted risks (do not change)", self._accepted(accepted))
        self._platform(brief, todo)
        brief.section("How to fix", self._how(todo, facts))
        self._rules(brief, facts)
        self._verify(brief)
        self._checklist(brief)

        return brief.markdown()

    def _facts(
        self,
        apps: Sequence[App],
        todo: list[dict[str, Any]],
        lockfiles: dict[str, list[str]],
        toolchains: dict[str, list[Toolchain]] | None = None,
    ) -> dict[str, AppFacts]:
        affected = {a["app_id"] for i in todo for a in i["apps"]}
        production = self.view.production_scopes(apps)
        out: dict[str, AppFacts] = {}

        for app in sorted(apps, key=lambda a: a.name.lower()):
            if app.id not in affected:
                continue

            repo = repo_of(self.db, app, self.rules)
            out[app.id] = AppFacts(
                app=app,
                url=repo.url,
                base=repo.base,
                default=repo.default,
                lockfiles=lockfiles.get(app.id, []),
                toolchains=(toolchains or {}).get(app.id, []),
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
            f"Fix {plural(len(todo), 'vulnerability', 'vulnerabilities')} ({by}) in {plural(len(facts), 'app')}: {names}.",
            f"Scope: {scope}. Project: `{project.name}`.",
            "",
            "Work app by app. For each app: one issue, one branch, one pull request that bumps the vulnerable dependencies to the fixed versions listed below, with lint, tests and build green.",
        ]

        if not todo:
            out[0:0] = ["Nothing to fix for this scope: stop here.", ""]

        return out

    def _context(self, scanned_at: datetime | None) -> list[str]:
        return [
            "Action Platform manages a project made of apps (repositories), each with git-flow rules, releases and deployments to scopes (environments such as dev, staging, prod). Its Security tab scans the lockfiles of every app, on the default branch and in the release each scope runs, against OSV.dev, and lists open vulnerabilities. This brief is generated from that list.",
            "",
            f"- Data source: OSV.dev. Last scan: {day(scanned_at)}.",
            "- In production: the vulnerable package version is a runtime dependency in the release a production scope currently runs. Fix first.",
            "- Scope: runtime (the app ships it), dev (only devDependencies or a development group pulls it in: it never runs in production, fix it after the runtime ones) or unknown (the lockfile does not say).",
            "- Fix available: OSV publishes a version that is not affected. Without one, nothing can be bumped.",
            "- Direct: the app declares the package itself; bump it in the manifest. Transitive: another dependency pulls it in; the dependency path shows who.",
            "- Severity comes from the advisory (critical, high, medium, low); CVSS is the 0-10 score when published. Fix in that order, production first.",
            "- Versions: the same vulnerability may exist in several versions; fix every installed version.",
        ]

    def _apps(self, facts: dict[str, AppFacts]) -> list[str]:
        out: list[str] = []

        for f in facts.values():
            out.append(f"### {f.app.name}")
            out.append(f"- Repository: {f.url or 'ask the platform for the URL'}")
            out.append(f"- Platform app id: `{f.app.registry_id}`.")
            out.append(
                f"- Default branch: `{f.default}`. Integration branch (base of your branch and PR): `{f.base}`."
            )
            out.append(
                f"- Ecosystems: {', '.join(sorted(f.ecosystems))}. Lockfiles read: "
                + (", ".join(f"`{p}`" for p in f.lockfiles) or "see the repository")
                + "."
            )

            out += _toolchain_lines(f)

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
        out: list[str] = []

        if not todo:
            return ["None."]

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
        out.append(self._fixed_in([item], item["fixed_in"]))
        out.append(self._scope([item]))
        out.append("- Where:")
        out += self._where(item, facts)
        out += self._engines([item], facts)

        if item["in_production"]:
            out.append("- Runs in production: yes")

        if item["summary"]:
            out.append(f"- Summary: {compact(item['summary'])}")

        links = [f"{OSV}{item['id']}"]
        links += [r for r in item["references"] if r not in links][:3]
        out += [f"- Reference: {r}" for r in links]
        out.append(f"- Action: {self._action(item, [item])}")
        out.append("")

        return out

    def _engines(
        self, items: Sequence[dict[str, Any]], facts: dict[str, AppFacts]
    ) -> list[str]:
        fixes: dict[str, dict[str, str]] = {}

        for item in items:
            fixes |= item.get("fix_engines") or {}

        chains = [
            chain
            for item in items
            for a in item["apps"]
            if (f := facts.get(a["app_id"])) is not None
            for chain in f.toolchains
        ]
        declared = sorted({c.engines["node"] for c in chains if c.engines.get("node")})
        lines = list(
            dict.fromkeys(
                (v, t.source)
                for c in chains
                if (t := c.tool("node")) is not None
                for v in t.versions
            )
        )
        package = items[0]["package"]
        out = []

        for fix in sorted(fixes, key=cmp_to_key(compare)):
            needs = fixes[fix].get("node")

            if not needs:
                continue

            drops = [d for e in declared for d in dropped(needs, e)]
            drops += dropped(needs, None, lines)

            if drops:
                out.append(
                    f"- Engines: {package} {fix} needs node `{needs}`, but the app runs on {', '.join(drops)}. Moving to {fix} drops them: a breaking change for the app. Prefer a fix that keeps them; otherwise raise the app's `engines` and CI Node versions in the same PR and say so in its description."
                )
            elif declared or lines:
                out.append(
                    f"- Engines: {package} {fix} needs node `{needs}`, which every Node version the app declares or CI runs meets."
                )
            else:
                out.append(
                    f"- Engines: {package} {fix} needs node `{needs}`; check it against the Node versions the app supports."
                )

        return out

    @staticmethod
    def _fixed_in(items: Sequence[dict[str, Any]], highest: str | None) -> str:
        pairs = per_version(items)

        if pairs and _split(pairs):
            return f"- Fixed in, per installed version: {'; '.join(_pair(*p) for p in pairs)}"

        if highest:
            return f"- Fixed in: {highest}"

        if len(items) > 1:
            return "- Fixed in: no fixed version published for some or all of them"

        return "- Fixed in: no fixed version published"

    def _action(
        self, item: dict[str, Any], items: Sequence[dict[str, Any]] = ()
    ) -> str:
        pairs = per_version(items or [item])

        if item["fixed_in"] is not None and pairs and _split(pairs):
            moves = ", ".join(f"{a} → {b}" for a, b in pairs if b)
            cross = [a for a, b in pairs if b and major_line(a) != major_line(b)]
            text = f"bump each installed copy of `{item['package']}` inside its own major line: {moves}."

            if len({b for _, b in pairs if b}) > 1:
                text += " Pin each copy through the parent that pulls it in, not one override that forces every copy to the highest fix."

            if cross:
                text += f" No fix exists inside the major line of {', '.join(cross)}: that move is a major bump, check the changelog and say so in the PR."

            return text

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
            self._fixed_in(bump.items, bump.fixed_in),
            self._scope(bump.items),
            "- Where:",
        ]
        out += self._where(lead, facts)
        out += self._engines(bump.items, facts)

        if any(i["in_production"] for i in bump.items):
            out.append("- Runs in production: yes")

        for item in bump.items:
            cvss = f", CVSS {item['cvss']}" if item["cvss"] is not None else ""
            fix = f"fixed in {item['fixed_in']}" if item["fixed_in"] else "no fix"
            aka = f" ({', '.join(item['aliases'])})" if item["aliases"] else ""
            out.append(
                f"- {item['id']}{aka}, {item['severity']}{cvss}, {fix}: {compact(item['summary'], 140)} {OSV}{item['id']}"
            )

        out.append(f"- Action: {self._action(lead, bump.items)}")
        out.append("")

        return out

    def _waiting(self, waiting: list[dict[str, Any]]) -> list[str]:
        if not waiting:
            return []

        out = [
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
            "The project decided to live with these. Do not touch them and do not open work for them.",
            "",
        ]

        for item in accepted:
            risk = item["accepted_risk"]
            until = f", until {risk['until']}" if risk["until"] else ""
            out.append(
                f"- {item['id']} ({item['package']}, {item['severity']}): {compact(risk['reason'], 160)}{until}"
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
            "General: change the smallest thing that removes the vulnerability. Stay inside the semver-compatible range when you can: when the installed major line has a fixed release, use it before a newer major. Never bump a major version silently: if the fix needs one, say so in the PR description and check the changelog for breaking changes. Regenerate the lockfile with the package manager, never edit it by hand. Re-read the lockfile afterwards: every installed copy of the package must be at the fixed version or later.",
            "",
        ]

        if NODE in ecosystems:
            out += ["### npm, pnpm, yarn", ""]
            pick = locks & {"npm", "pnpm", "yarn"}
            out += [
                "- Direct dependency: raise its range in `package.json` to the fixed version, then reinstall.",
                "- Transitive dependency: first bump the direct dependency that pulls it in. If no release of that parent fixes it, pin the child: `overrides` in `package.json` (npm), `pnpm.overrides` (pnpm) or `resolutions` (yarn).",
                '- Key an override by its parent (`"overrides": {"glob": {"minimatch": "^3.1.3"}}`), not by a version range (`"minimatch@<3.1.3"`): npm versions read range keys differently, so a lockfile one npm writes from them may not be the one CI\'s npm accepts.',
            ]

            if any(_toolchain_lines(f) for f in facts.values()):
                out.append(
                    "- Regenerate the lockfile with the package manager version CI runs (see Toolchain under Apps), never a newer one."
                )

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

    def _platform(self, brief: Brief, todo: Sequence[dict[str, Any]]) -> None:
        if not todo:
            return

        brief.platform(
            [
                (
                    "open_security_fix_pr",
                    "start here, once per app (`project` and the app id under Apps). The platform bumps the app's vulnerable dependencies to their fixed versions, regenerates the lockfiles with their package manager and opens the pull request itself, on a `bugfix/<date>-security-<slug>` branch it creates: it needs no issue and no branch from you. An open fix pull request of the app is answered as it is.",
                ),
                (
                    "job_status",
                    "follow the job it answers; its result names the pull request and every finding it left, with the reason. Fix only what it left, by hand, following the rules below.",
                ),
            ],
            heading="Fastest path: the platform's fix pull request",
        )

    def _rules(self, brief: Brief, facts: dict[str, AppFacts]) -> None:
        bases = ", ".join(f"`{f.app.name}`: `{f.base}`" for f in facts.values())
        brief.gitflow(
            issue=f"A fix by hand (what `open_security_fix_pr` left, or the whole fix when you do not use it) needs one issue per app on its GitHub or GitLab repository: reference the issue if one exists, open it with the {brief.tool('create_issue')} tool of the `action-platform` MCP server if your client lists that tool (the app id is listed under Apps), or ask the user to open one. Its number is the `code` you pass to {brief.tool('start_branch')}. One branch and one pull request per app; never mix apps or concerns.",
            kinds=("bugfix", "chore"),
            purpose="dependency fixes",
            example="bugfix/123-bump-axios",
            base=f"Base branch of your branch and of the PR, per app: {bases or 'the integration branch of the app'}.",
            commit="Dependency fixes use `fix(deps): bump axios to 1.21.0 (CVE-2026-31201)`",
            pr="Open the PR against the base branch, list every vulnerability id fixed and every major bump in its description, and wait for CI to be green.",
        )

    def _verify(self, brief: Brief) -> None:
        brief.verification(
            f"- After the PR is merged, re-scan: press Scan now in the project's Security tab, or call the {brief.tool('scan_project_security')} tool of the `action-platform` MCP server.",
            "- A vulnerability leaves the list only when a release that contains the fix runs in every scope that ran a vulnerable version. After the merge it shows as fix merged (cut a release), then released (deploy that release to each scope listed); the scan after each deploy marks it fixed.",
            "- A dev-only vulnerability (Scope: dev) ships in no release, so it needs no release or deploy: the scan after the merge marks it fixed once the default branch no longer has it. This holds for a library too.",
            "- If the vulnerability stays after a scan, the lockfile still resolves an affected version: look for a second copy of the package or a parent that pins it.",
        )

    def _checklist(self, brief: Brief) -> None:
        brief.checklist(
            "Each app fixed by `open_security_fix_pr`, or by hand with one issue and one branch named `<kind>/<issue>-<slug>`.",
            "Every listed package bumped to the fixed version or later; lockfile regenerated.",
            "No major bump without a note in the PR.",
            "Lint, tests and build pass locally.",
            "Conventional Commits, no attribution lines, no secrets.",
            "PR opened against the integration branch, CI green.",
            "Packages with no fix reported for a decision, not guessed.",
            "Re-scan after merge shows the vulnerabilities gone.",
        )
