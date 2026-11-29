"""The project's Security tab: open findings grouped by vulnerability across apps, ordered by what to fix first; the per-app matrix; the weekly trend; accepted risks."""

from __future__ import annotations

import json
import re
import statistics
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta
from functools import cmp_to_key
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session as DbSession

from action_platform.core.vulnerabilities.advisory import LEVELS
from action_platform.core.vulnerabilities.packages import compare
from app.core.db.models import (
    AcceptedRisk,
    App,
    Job,
    Project,
    PullRequest,
    Scope,
    VulnerabilityFinding,
)
from app.core.errors import Invalid, NotFound
from app.core.shared.clock import now
from app.repositories.security import BRANCH, SCOPE, SecurityStore
from app.services.jobs.kinds import Kind
from app.services.security.scan import deployed

PRODUCTION = ("high", "critical")
PRODUCTION_NAMES = ("prod", "production")
BOTS = ("dependabot", "renovate")
FIX_BRANCH = re.compile(r"^bugfix/\d{8}-security-[A-Za-z0-9._-]+$")
FILTERS = ("all", "prod", "fixable", "fixed")
STATUSES = ("open", "fix_merged", "released", "fixed")
RUNTIME, DEV, UNKNOWN = "runtime", "dev", "unknown"
HISTORY = timedelta(days=90)


@dataclass
class Group:
    id: str
    rows: list[VulnerabilityFinding] = field(default_factory=list)

    @property
    def fixed_in(self) -> str | None:
        fixes = [r.fix for r in self.rows if r.fix]

        return max(fixes, key=cmp_to_key(compare)) if fixes else None

    @property
    def severity(self) -> str:
        return min((r.severity for r in self.rows), key=_rank)

    @property
    def first_seen(self) -> datetime:
        return min(r.first_seen_at for r in self.rows)


def _rank(severity: str) -> int:
    return LEVELS.index(severity) if severity in LEVELS else len(LEVELS) - 1


def _json(raw: str | None) -> list[Any]:
    try:
        value = json.loads(raw or "[]")
    except ValueError:
        return []

    return value if isinstance(value, list) else []


class SecurityView:
    def __init__(self, db: DbSession) -> None:
        self.db = db
        self.store = SecurityStore(db)

    def production_scopes(self, apps: Sequence[App]) -> dict[str, set[str]]:
        """For each app, the scopes that count as production: criticality high or critical, or named prod/production when the app declares none."""
        ids = [a.id for a in apps]
        out: dict[str, set[str]] = {i: set() for i in ids}
        declared: dict[str, set[str]] = {i: set() for i in ids}

        if ids:
            for row in self.db.scalars(select(Scope).where(Scope.app_id.in_(ids))):
                declared[row.app_id].add(row.name)

                if row.criticality in PRODUCTION:
                    out[row.app_id].add(row.name)

        for app_id in ids:
            if not declared[app_id]:
                out[app_id] = set(PRODUCTION_NAMES)

        return out

    def _in_production(
        self, row: VulnerabilityFinding, production: dict[str, set[str]]
    ) -> bool:
        return (
            row.ref_kind == "scope"
            and row.dev is not True
            and row.ref_name in production.get(row.app_id, set())
        )

    def _risks(self, project: Project, at: datetime) -> list[AcceptedRisk]:
        return [
            r
            for r in self.store.risks(project.id)
            if r.until is None
            or r.until >= at.replace(hour=0, minute=0, second=0, microsecond=0)
        ]

    def _fix_prs(self, apps: Sequence[App]) -> dict[str, list[PullRequest]]:
        ids = [a.id for a in apps]

        if not ids:
            return {}

        out: dict[str, list[PullRequest]] = {}

        for pr in self.db.scalars(
            select(PullRequest).where(
                PullRequest.app_id.in_(ids), PullRequest.state == "open"
            )
        ):
            if FIX_BRANCH.match(pr.head) or any(
                bot in (pr.author or "").lower() for bot in BOTS
            ):
                out.setdefault(pr.app_id, []).append(pr)

        return out

    def fix_pr(self, app: App, number: int) -> PullRequest | None:
        """The open fix pull request `number` of `app`: one of the platform's own, or a dependency bot's."""
        return next(
            (p for p in self._fix_prs([app]).get(app.id, []) if p.number == number),
            None,
        )

    def fix_pr_numbers(self, app: App) -> list[int]:
        return sorted(p.number for p in self._fix_prs([app]).get(app.id, []))

    def platform_fix_pr(self, app_id: str) -> PullRequest | None:
        """The open pull request the platform's `security_fix` job opened for the app, the newest when there are several."""
        return next(
            (
                pr
                for pr in self.db.scalars(
                    select(PullRequest)
                    .where(PullRequest.app_id == app_id, PullRequest.state == "open")
                    .order_by(PullRequest.number.desc())
                )
                if FIX_BRANCH.match(pr.head)
            ),
            None,
        )

    def collect(
        self, project: Project, apps: Sequence[App]
    ) -> tuple[list[dict[str, Any]], list[str]]:
        """Every vulnerability not fixed yet, in fix-first order, with the ids of the apps it was read from. It stays until every scope that ran a vulnerable version runs a fixed one, whatever the default branch says."""
        at = now()
        ids = [a.id for a in apps]
        names = {a.id: a.name for a in apps}
        production = self.production_scopes(apps)
        groups: dict[str, Group] = {}

        for row in self.store.findings(ids):
            groups.setdefault(row.vuln_id, Group(row.vuln_id)).rows.append(row)

        risks = self._risks(project, at)
        prs = self._fix_prs(apps)
        released = self.store.released(ids)
        items = [
            self._item(g, names, production, risks, prs, released)
            for g in groups.values()
        ]
        items.sort(
            key=lambda i: (
                not i["in_production"],
                i["scope"] == DEV,
                i["fixed_in"] is None,
                _rank(i["severity"]),
                i["first_seen"],
                i["id"],
            )
        )

        return items, ids

    def history(self, project: Project, apps: Sequence[App]) -> list[dict[str, Any]]:
        """The vulnerabilities fixed everywhere in the last 90 days, the latest fixed first."""
        at = now()
        ids = [a.id for a in apps]
        names = {a.id: a.name for a in apps}
        production = self.production_scopes(apps)
        groups: dict[str, Group] = {}

        for row in self.store.findings(ids, since=at - HISTORY):
            groups.setdefault(row.vuln_id, Group(row.vuln_id)).rows.append(row)

        risks = self._risks(project, at)
        items = [
            self._item(g, names, production, risks, {}, {})
            for g in groups.values()
            if g.rows and all(r.fixed_at is not None for r in g.rows)
        ]
        items.sort(key=lambda i: (i["fixed_at"], i["id"]), reverse=True)

        return items

    def overview(
        self,
        project: Project,
        apps: Sequence[App],
        filter: str = "all",
        page: int = 1,
        per_page: int = 25,
    ) -> dict[str, Any]:
        if filter not in FILTERS:
            raise Invalid(f"filter is one of {', '.join(FILTERS)}")

        items, ids = self.collect(project, apps)
        summary: dict[str, Any] = {level: 0 for level in LEVELS if level != "unknown"}

        for item in items:
            if item["severity"] in summary:
                summary[item["severity"]] += 1

        prod = [i for i in items if i["in_production"]]
        fixable = [i for i in items if i["fixed_in"] is not None]
        fixed = self.history(project, apps)
        summary.update(
            total=len(items),
            in_production=len(prod),
            fixable=len(fixable),
            median_days_to_fix=self._median_days(ids),
        )
        shown = {"all": items, "prod": prod, "fixable": fixable, "fixed": fixed}[filter]
        page = max(1, page)
        per_page = max(1, min(per_page, 100))
        start = (page - 1) * per_page
        scans = self.store.scans(ids)

        return {
            "scanned_at": max((s.scanned_at for s in scans.values()), default=None),
            "scanning": self.scanning(ids),
            "summary": summary,
            "filters": {
                "all": len(items),
                "prod": len(prod),
                "fixable": len(fixable),
                "fixed": len(fixed),
            },
            "items": shown[start : start + per_page],
            "total": len(shown),
            "page": page,
            "per_page": per_page,
        }

    def scan_state(self, apps: Sequence[App]) -> dict[str, Any]:
        ids = [a.id for a in apps]

        return {
            "scanning": self.scanning(ids),
            "scanned_at": max(
                (s.scanned_at for s in self.store.scans(ids).values()), default=None
            ),
        }

    def scanning(self, ids: Sequence[str]) -> bool:
        if not ids:
            return False

        return (
            self.db.scalar(
                select(Job.id).where(
                    Job.kind == Kind.SECURITY_SCAN,
                    Job.app_id.in_(ids),
                    Job.status.in_(("queued", "running")),
                )
            )
            is not None
        )

    def _item(
        self,
        group: Group,
        names: dict[str, str],
        production: dict[str, set[str]],
        risks: list[AcceptedRisk],
        prs: dict[str, list[PullRequest]],
        released: dict[str, tuple[str, set[str]]],
    ) -> dict[str, Any]:
        rows = group.rows
        packages = sorted({r.package for r in rows})
        package = max(packages, key=lambda p: sum(r.package == p for r in rows))
        sample = max(rows, key=lambda r: (r.score or 0, -_rank(r.severity)))
        by_app: dict[str, list[VulnerabilityFinding]] = {}

        for row in rows:
            by_app.setdefault(row.app_id, []).append(row)

        apps = [
            self._app(
                group.id,
                app_id,
                names.get(app_id, app_id),
                app_rows,
                prs,
                released,
                production,
            )
            for app_id, app_rows in sorted(
                by_app.items(), key=lambda kv: names.get(kv[0], kv[0])
            )
        ]
        aliases = sorted({a for r in rows for a in _json(r.aliases)} - {group.id})
        references: list[str] = []

        for row in rows:
            for ref in _json(row.references):
                if ref not in references:
                    references.append(ref)

        return {
            "id": group.id,
            "aliases": aliases,
            "package": package,
            "ecosystem": sample.ecosystem,
            "versions": sorted(
                {r.package_version for r in rows}, key=cmp_to_key(compare)
            ),
            "severity": group.severity,
            "cvss": max((r.score for r in rows if r.score is not None), default=None),
            "summary": sample.summary,
            "direct": any(r.direct for r in rows),
            "scope": scope_of(rows),
            "fix_engines": _fix_engines(rows),
            "fixes": _fixes(rows),
            "fixed_in": group.fixed_in,
            "in_production": any(self._in_production(r, production) for r in rows),
            "first_seen": group.first_seen,
            "accepted_risk": _accepted(group.id, set(by_app), risks),
            "status": min(
                (a["status"] for a in apps), key=STATUSES.index, default="fixed"
            ),
            "fixed_at": max(r.fixed_at for r in rows)
            if all(r.fixed_at is not None for r in rows)
            else None,
            "apps": apps,
            "references": references,
        }

    def _app(
        self,
        vuln_id: str,
        app_id: str,
        name: str,
        rows: list[VulnerabilityFinding],
        prs: dict[str, list[PullRequest]],
        released: dict[str, tuple[str, set[str]]],
        production: dict[str, set[str]],
    ) -> dict[str, Any]:
        refs: dict[tuple[str, str], dict[str, Any]] = {}

        for row in sorted(rows, key=lambda r: (r.ref_kind != "branch", r.ref_name)):
            ref: dict[str, Any] = {"kind": row.ref_kind, "name": row.ref_name}

            if row.ref_kind == "scope":
                ref["version"] = row.version

            refs.setdefault((row.ref_kind, row.ref_name), ref)

        paths = [p for r in rows if (p := _json(r.dep_path))]
        packages = {r.package.lower() for r in rows}
        pr = next(
            (
                p
                for p in sorted(prs.get(app_id, []), key=lambda p: -p.number)
                if any(pkg in p.title.lower() for pkg in packages)
                or (FIX_BRANCH.match(p.head) and any(r.fix for r in rows))
            ),
            None,
        )

        live = [r for r in rows if r.fixed_at is None]
        prod = production.get(app_id, set())
        scopes = sorted(
            {r.ref_name for r in live if r.ref_kind == SCOPE},
            key=lambda s: (s not in prod, s),
        )
        newest = released.get(app_id)
        release = None

        if not live:
            status = "fixed"
        elif any(r.ref_kind == BRANCH for r in live):
            status = "open"
        elif newest is not None and vuln_id not in newest[1]:
            status, release = "released", newest[0]
        else:
            status = "fix_merged"

        return {
            "app_id": app_id,
            "name": name,
            "status": status,
            "release": release,
            "deploy_to": scopes if status in ("fix_merged", "released") else [],
            "refs": list(refs.values()),
            "path": min(paths, key=len) if paths else [],
            "fix_pr": {"number": pr.number, "url": pr.url} if pr else None,
        }

    def _pairs(self, ids: Sequence[str]) -> list[tuple[datetime, datetime | None]]:
        """Per (app, vulnerability): when it was first seen, and when it was fixed everywhere (None while open somewhere)."""
        pairs: dict[tuple[str, str], list[VulnerabilityFinding]] = {}

        for row in self.store.every_finding(ids):
            pairs.setdefault((row.app_id, row.vuln_id), []).append(row)

        out = []

        for rows in pairs.values():
            opened = min(r.first_seen_at for r in rows)
            open_rows = [r for r in rows if r.fixed_at is None]
            fixed = None if open_rows else max(r.fixed_at for r in rows if r.fixed_at)
            out.append((opened, fixed))

        return out

    def _median_days(self, ids: Sequence[str]) -> int | None:
        days = [
            (fixed - opened).total_seconds() / 86400
            for opened, fixed in self._pairs(ids)
            if fixed is not None
        ]

        return round(statistics.median(days)) if days else None

    def trend(self, apps: Sequence[App], weeks: int = 5) -> dict[str, Any]:
        weeks = max(1, min(weeks, 52))
        today = now().date()
        monday = today - timedelta(days=today.weekday())
        starts = [monday - timedelta(weeks=weeks - 1 - i) for i in range(weeks)]
        counts = {s: {"opened": 0, "fixed": 0} for s in starts}

        def week_of(moment: datetime) -> date | None:
            day = moment.date()
            start = day - timedelta(days=day.weekday())

            return start if start in counts else None

        for opened, fixed in self._pairs([a.id for a in apps]):
            if (w := week_of(opened)) is not None:
                counts[w]["opened"] += 1

            if fixed is not None and (w := week_of(fixed)) is not None:
                counts[w]["fixed"] += 1

        return {"weeks": [{"start": s, **counts[s]} for s in starts]}

    def apps(self, apps: Sequence[App]) -> dict[str, Any]:
        ids = [a.id for a in apps]
        production = self.production_scopes(apps)
        scans = self.store.scans(ids)
        open_rows: dict[str, dict[str, str]] = {i: {} for i in ids}

        for row in self.store.findings(ids):
            known = open_rows[row.app_id].get(row.vuln_id)

            if known is None or _rank(row.severity) < _rank(known):
                open_rows[row.app_id][row.vuln_id] = row.severity

        items = []

        for app in apps:
            counts = dict.fromkeys(("critical", "high", "medium", "low"), 0)

            for severity in open_rows[app.id].values():
                if severity in counts:
                    counts[severity] += 1

            running = deployed(self.db, app.id)
            prod = sorted(s for s in running if s in production[app.id])
            scan = scans.get(app.id)
            items.append(
                {
                    "app_id": app.id,
                    "name": app.name,
                    **counts,
                    "production": {"scope": prod[0], "version": running[prod[0]][0]}
                    if prod
                    else None,
                    "sources": ["osv"]
                    if scan is not None and scan.error is None
                    else [],
                    "scanned_at": scan.scanned_at if scan else None,
                    "error": scan.error if scan else None,
                }
            )

        items.sort(key=lambda i: i["name"].lower())

        return {"items": items}

    def accept(
        self,
        project: Project,
        apps: Sequence[App],
        vuln_id: str,
        app_id: str | None,
        reason: str,
        until: date | None,
        by: str | None,
        by_user_id: str | None,
    ) -> AcceptedRisk:
        if app_id is not None and app_id not in {a.id for a in apps}:
            raise NotFound("app not found")

        if until is not None and until < now().date():
            raise Invalid("until is in the past")

        return self.store.accept(
            project.id,
            app_id,
            vuln_id,
            reason.strip(),
            datetime.combine(until, time()) if until else None,
            by,
            by_user_id,
        )

    def revoke(self, project: Project, vuln_id: str, app_id: str | None) -> None:
        if not self.store.revoke(project.id, vuln_id, app_id):
            raise NotFound("no accepted risk for this vulnerability")


def _fixes(rows: Sequence[VulnerabilityFinding]) -> dict[str, str | None]:
    """Per installed version, the version that fixes it."""
    out: dict[str, str | None] = {}

    for row in rows:
        known = out.get(row.package_version)

        if known is None or (row.fix and compare(row.fix, known) > 0):
            out[row.package_version] = row.fix or known

    return out


def _fix_engines(rows: Sequence[VulnerabilityFinding]) -> dict[str, dict[str, str]]:
    out: dict[str, dict[str, str]] = {}

    for row in rows:
        if not row.fix or not row.fix_engines:
            continue

        try:
            value = json.loads(row.fix_engines)
        except ValueError:
            continue

        if isinstance(value, dict):
            out[row.fix] = value

    return out


def scope_of(rows: Sequence[VulnerabilityFinding]) -> str:
    """`runtime` when any copy is a runtime dependency, `dev` when every copy is a development one, else `unknown`."""
    if any(r.dev is False for r in rows):
        return RUNTIME

    if rows and all(r.dev is True for r in rows):
        return DEV

    return UNKNOWN


def _accepted(
    vuln_id: str, app_ids: set[str], risks: list[AcceptedRisk]
) -> dict[str, Any] | None:
    """The risk accepted for the whole project, or for every app it affects."""
    mine = [r for r in risks if r.vuln_id == vuln_id]
    whole = next((r for r in mine if r.app_id is None), None)
    covered = {r.app_id for r in mine if r.app_id}
    chosen = whole or (
        next((r for r in mine if r.app_id), None) if app_ids <= covered else None
    )

    if chosen is None:
        return None

    return {
        "reason": chosen.reason,
        "until": chosen.until.date() if chosen.until else None,
        "by": chosen.by,
    }


def risk_view(row: AcceptedRisk) -> dict[str, Any]:
    return {
        "vuln_id": row.vuln_id,
        "app_id": row.app_id,
        "reason": row.reason,
        "until": row.until.date() if row.until else None,
        "by": row.by,
    }
