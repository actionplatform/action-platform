"""The management dashboard: overview, delivery and risk over the projects a caller sees, for the last 7, 30 or 90 days, with a short cache."""

from __future__ import annotations

from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any, Protocol, TypeVar

from action_platform.core.flow import gitflow
from app.core.db import DbSession
from app.core.db.models import App, Project
from app.core.errors import Invalid
from app.core.shared.cache import TtlCache
from app.core.shared.clock import now
from app.repositories.management import ManagementReads
from app.services.insights import metrics as m
from app.services.insights.timeline import Timeline
from app.services.security import SecurityView
from app.services.security.view import BOTS, FIX_BRANCH

SECTIONS = ("overview", "delivery", "risk")
SCOPES = ("org", "project")
REVIEW_STATS = ("lead_time", "stages", "reviewed")
ATTENTION = 10
PULL_HISTORY = timedelta(days=180)
R = TypeVar("R")


class _OfApp(Protocol):
    @property
    def app_id(self) -> str: ...


A = TypeVar("A", bound=_OfApp)


def _by_key(rows: Iterable[R], key: Callable[[R], str]) -> dict[str, list[R]]:
    out: dict[str, list[R]] = {}

    for row in rows:
        out.setdefault(key(row), []).append(row)

    return out


def _app_of(row: _OfApp) -> str:
    return row.app_id


def _by_app(rows: Iterable[A]) -> dict[str, list[A]]:
    return _by_key(rows, _app_of)


def _among(groups: dict[str, list[R]], ids: Iterable[str]) -> list[R]:
    return [row for app_id in ids for row in groups.get(app_id, ())]


def _fix_pull(pull: Any) -> bool:
    author = (pull.author or "").lower()

    return pull.state == "open" and (
        bool(FIX_BRANCH.match(pull.head)) or any(b in author for b in BOTS)
    )


def _fixes(pull: Any, pair: m.VulnPair) -> bool:
    return pair.package.lower() in pull.title.lower() or bool(
        FIX_BRANCH.match(pull.head) and pair.fix
    )


def _has_develop(snapshot: dict[str, Any], pulls: Iterable[Any]) -> bool:
    return any(
        isinstance(b, dict) and b.get("name") == "develop"
        for b in snapshot.get("branches") or []
    ) or any(p.base == "develop" for p in pulls)


@dataclass(frozen=True)
class Audience:
    """What the caller sees: the projects, the ones whose vulnerable packages they may read, whether teams are compared, and the one app a token is limited to."""

    projects: tuple[Project, ...]
    reveal: frozenset[str]
    compare_teams: bool
    app_id: str | None = None

    def key(self) -> str:
        return "|".join(
            [
                ",".join(sorted(p.id for p in self.projects)),
                ",".join(sorted(self.reveal)),
                str(self.compare_teams),
                self.app_id or "",
            ]
        )


@dataclass
class Facts:
    at: datetime
    current: m.Window
    previous: m.Window
    weeks: list
    apps: list[App]
    projects: list[Project]
    project_of: dict[str, Project]
    production: dict[str, set[str]]
    prod_deploys: list[Any]
    first: dict[str, tuple[str, datetime]]
    carried: dict[str, list[Any]]
    releases: list[Any]
    pulls: list[Any]
    runs: list[Any]
    pairs: list[m.VulnPair]
    findings: list[Any]
    fixing: set[str]
    on_platform: set[str]
    ci: dict[str, str | None]
    protection: dict[str, dict[str, Any]]
    branches: dict[str, str]
    snapshots: dict[str, dict[str, Any]]
    collecting_since: datetime | None
    teams: dict[str, str] = field(default_factory=dict)
    apps_by_project: dict[str, list[App]] = field(init=False)
    deployed: Timeline[Any] = field(init=False)
    releases_by_app: dict[str, list[Any]] = field(init=False)
    pulls_by_app: dict[str, list[Any]] = field(init=False)
    runs_by_app: dict[str, list[Any]] = field(init=False)
    pairs_by_app: dict[str, list[m.VulnPair]] = field(init=False)
    shipped: Timeline[tuple[str, str, datetime]] = field(init=False)
    restored: Timeline[tuple[str, datetime, float]] = field(init=False)
    merged: Timeline[Any] = field(init=False)
    fix_pulls: dict[str, list[Any]] = field(init=False)
    develop: set[str] = field(init=False)

    def __post_init__(self) -> None:
        self.apps_by_project = _by_key(self.apps, lambda a: a.project_id)
        self.deployed = Timeline(self.prod_deploys, _app_of, m.moment_of)
        self.releases_by_app = _by_app(self.releases)
        self.pulls_by_app = _by_app(self.pulls)
        self.runs_by_app = _by_app(self.runs)
        self.pairs_by_app = _by_app(self.pairs)
        self.shipped = Timeline(
            ((r, a, at) for r, (a, at) in self.first.items()),
            lambda row: row[1],
            lambda row: row[2],
        )
        self.restored = Timeline(
            (
                (app_id, at, seconds)
                for app_id, rows in _by_app(self.prod_deploys).items()
                for at, seconds in m.restores(rows)
            ),
            lambda row: row[0],
            lambda row: row[1],
        )
        self.merged = Timeline(self.pulls, _app_of, lambda p: p.merged_at)
        self.fix_pulls = _by_app(p for p in self.pulls if _fix_pull(p))
        self.develop = {
            a.id
            for a in self.apps
            if _has_develop(
                self.snapshots.get(a.registry_id) or {},
                self.pulls_by_app.get(a.id, ()),
            )
        }

    def ids(self, project_ids: Iterable[str] | None = None) -> set[str]:
        if project_ids is None:
            return {a.id for a in self.apps}

        return {a.id for p in set(project_ids) for a in self.apps_by_project.get(p, ())}

    def default_branch(self, app: App) -> str:
        return self.branches.get(app.registry_id) or "main"


def _page(items: list[Any], page: int, per_page: int) -> dict[str, Any]:
    page = max(1, int(page))
    per_page = max(1, min(int(per_page), 100))
    start = (page - 1) * per_page

    return {
        "items": items[start : start + per_page],
        "total": len(items),
        "page": page,
        "per_page": per_page,
    }


def _stat(current: float | None, previous: float | None) -> dict[str, Any]:
    return {
        "value": current,
        "previous": previous,
        "delta": m.delta(current, previous),
    }


_facts: TtlCache[Facts] = TtlCache(ttl=30.0, size=64)


class Management:
    def __init__(self, db: DbSession) -> None:
        self.db = db
        self.reads = ManagementReads(db)

    def section(
        self,
        organization_id: str,
        audience: Audience,
        scope: str,
        period: int,
        section: str,
        page: int = 1,
        per_page: int = 25,
        project_id: str | None = None,
    ) -> dict[str, Any]:
        if section not in SECTIONS:
            raise Invalid(f"section is one of {', '.join(SECTIONS)}")

        if scope not in SCOPES:
            raise Invalid(f"scope is one of {', '.join(SCOPES)}")

        if period not in m.PERIODS:
            raise Invalid(f"period is one of {', '.join(map(str, m.PERIODS))}")

        facts = self.cached_facts(organization_id, audience, period)
        body: dict[str, Any] = {
            "scope": scope,
            "project_id": project_id,
            "section": section,
            "period": period,
            "start": facts.current.start,
            "end": facts.current.end,
            "previous_start": facts.previous.start,
            "collecting_since": facts.collecting_since,
            "collecting": [],
            "overview": None,
            "delivery": None,
            "risk": None,
        }

        if section == "overview":
            body["overview"] = self.overview(facts, audience, page, per_page)
        elif section == "delivery":
            body["delivery"] = self.delivery(facts, page, per_page)
        else:
            body["risk"] = self.risk(facts, audience, page, per_page)

        body["collecting"] = self._collecting(facts, body)

        return body

    def cached_facts(
        self, organization_id: str, audience: Audience, period: int
    ) -> Facts:
        key = f"{organization_id}:{period}:{audience.key()}"
        facts = _facts.get(key)

        if facts is None:
            facts = self.facts(organization_id, audience, period)
            _facts.put(key, facts)

        return facts

    def facts(self, organization_id: str, audience: Audience, period: int) -> Facts:
        at = now()
        current, previous = m.windows(period, at)
        weeks = m.week_starts(at)
        since = min(previous.start, datetime.combine(weeks[0], datetime.min.time()))
        rows = self.reads.apps([p.id for p in audience.projects])

        if audience.app_id:
            rows = [(a, p) for a, p in rows if a.id == audience.app_id]

        apps = [a for a, _ in rows]
        ids = [a.id for a in apps]
        registry = [a.registry_id for a in apps]
        production = SecurityView(self.db).production_scopes(apps)
        recent = [
            d
            for d in self.reads.deployments(ids, since)
            if d.stage and d.stage in production.get(d.app_id, set())
        ]
        released = {d.release_id for d in recent if d.release_id}
        history = [
            d
            for d in self.reads.deployments_of(sorted(released))
            if d.stage and d.stage in production.get(d.app_id, set())
        ]
        releases = self.reads.releases(ids)
        pulls = self.reads.pull_requests(ids, since - PULL_HISTORY)
        adoption = self.reads.adoption(ids)
        manifests = self.reads.manifests(registry)
        findings = self.reads.findings(ids, since)

        return Facts(
            at=at,
            current=current,
            previous=previous,
            weeks=weeks,
            apps=apps,
            projects=sorted(audience.projects, key=lambda p: p.name.lower()),
            project_of={a.id: p for a, p in rows},
            production=production,
            prod_deploys=recent,
            first=m.first_shipped(history),
            carried=m.release_pulls(releases, pulls),
            releases=releases,
            pulls=pulls,
            runs=self.reads.ci_runs(ids, since),
            pairs=m.vuln_pairs(findings, production),
            findings=findings,
            fixing=self.reads.fixing(ids),
            on_platform={
                a.id
                for a in apps
                if a.registry_id in manifests or adoption.get(a.id) == "installed"
            },
            ci=self.reads.ci_of(organization_id, apps),
            protection=self.reads.protection(ids),
            branches=self.reads.default_branches(registry),
            snapshots=self.reads.snapshots(registry),
            collecting_since=min((a.reviews_since for a in apps), default=None),
            teams=self.reads.teams(organization_id),
        )

    def _deploys(self, facts: Facts, ids: set[str], window: m.Window) -> list[Any]:
        return m.counted(facts.deployed.within(ids, window), window)

    def _shipped(
        self, facts: Facts, ids: set[str], window: m.Window
    ) -> list[m.Shipped]:
        first = {r: (a, at) for r, a, at in facts.shipped.within(ids, window)}

        return m.shipped_in(first, facts.carried, window)

    def _lead(self, facts: Facts, ids: set[str], window: m.Window) -> float | None:
        return m.median(m.lead_seconds(self._shipped(facts, ids, window)))

    def _restore(self, facts: Facts, ids: set[str], window: m.Window) -> float | None:
        return m.median(seconds for _, _, seconds in facts.restored.within(ids, window))

    def _open_pairs(
        self, facts: Facts, ids: set[str], at: datetime
    ) -> list[m.VulnPair]:
        return [p for p in _among(facts.pairs_by_app, ids) if p.open_at(at)]

    def _critical_high(self, facts: Facts, ids: set[str], at: datetime) -> int:
        return sum(p.severity in m.SLA_DAYS for p in self._open_pairs(facts, ids, at))

    def _stalled(self, facts: Facts, app: App) -> dict[str, Any] | None:
        """The app's last stable tag, when it is older than `STALL_DAYS` and commits wait after it on the default branch."""
        snapshot = facts.snapshots.get(app.registry_id) or {}
        tags = [
            r
            for r in snapshot.get("releases") or []
            if isinstance(r, dict) and not r.get("prerelease") and r.get("date")
        ]

        if not tags:
            return None

        last = tags[0]

        try:
            tagged = datetime.fromisoformat(str(last["date"])[:10])
        except ValueError:
            return None

        days = (facts.at - tagged).days

        if days <= m.STALL_DAYS:
            return None

        sha = str(last.get("sha") or "")
        commits = [c for c in snapshot.get("commits") or [] if isinstance(c, dict)]
        rules = gitflow.current()
        waiting = 0
        found = False

        for c in commits:
            ref = str(c.get("sha") or "")

            if sha and ref and (ref.startswith(sha) or sha.startswith(ref)):
                found = True

                break

            if not rules.release_re.match(str(c.get("subject") or "")):
                waiting += 1

        if waiting == 0:
            return None

        return {
            **self._app_ref(facts, app),
            "tag": last.get("tag"),
            "days_since_tag": days,
            "commits": waiting,
            "more": not found,
        }

    def _app_ref(self, facts: Facts, app: App) -> dict[str, Any]:
        project = facts.project_of[app.id]

        return {
            "app_id": app.id,
            "app": app.name,
            "project_id": project.id,
            "project": project.name,
        }

    def _protected(self, facts: Facts, app: App) -> bool:
        state = facts.protection.get(app.id) or {}
        branches = state.get("branches") or []

        return bool(state.get("active")) and (
            not branches or facts.default_branch(app) in branches
        )

    def _merged(self, facts: Facts, ids: Iterable[str], window: m.Window) -> list[Any]:
        return facts.merged.within(ids, window)

    def _gitflow(
        self, facts: Facts, apps: Iterable[App], window: m.Window
    ) -> tuple[int, int]:
        ok = total = 0

        for app in apps:
            a, b = m.gitflow_share(
                self._merged(facts, [app.id], window),
                facts.default_branch(app),
                app.id in facts.develop,
            )
            ok += a
            total += b

        return ok, total

    def overview(
        self, facts: Facts, audience: Audience, page: int, per_page: int
    ) -> dict[str, Any]:
        ids = facts.ids()
        cur, prev = facts.current, facts.previous
        now_deploys = self._deploys(facts, ids, cur)
        old_deploys = self._deploys(facts, ids, prev)
        weekly = []

        for start in facts.weeks:
            week = self._deploys(facts, ids, m.week_window(start))
            weekly.append(
                {
                    "start": start,
                    "success": sum(d.status in m.SHIPPED for d in week),
                    "failed": sum(d.status in m.FAILED for d in week),
                }
            )

        kpis = {
            "deploys": _stat(len(now_deploys), len(old_deploys)),
            "change_failure_rate": _stat(
                m.change_failure_rate(now_deploys), m.change_failure_rate(old_deploys)
            ),
            "lead_time": _stat(
                self._lead(facts, ids, cur), self._lead(facts, ids, prev)
            ),
            "time_to_restore": _stat(
                self._restore(facts, ids, cur), self._restore(facts, ids, prev)
            ),
            "open_vulnerabilities": _stat(
                self._critical_high(facts, ids, facts.at),
                self._critical_high(facts, ids, prev.end),
            ),
            "apps_on_platform": {
                "value": len(facts.on_platform & ids),
                "total": len(ids),
                "previous": None,
                "delta": None,
            },
        }

        return {
            "kpis": kpis,
            "weekly": weekly,
            "attention": self._attention(facts, audience),
            "projects": _page(self._scorecard(facts), page, per_page),
        }

    def _attention(self, facts: Facts, audience: Audience) -> dict[str, Any]:
        overdue = sorted(
            (
                p
                for p in facts.pairs
                if p.severity == "critical" and p.overdue(facts.at)
            ),
            key=lambda p: p.opened,
        )
        stalled = [s for app in facts.apps if (s := self._stalled(facts, app))]
        stalled.sort(key=lambda s: -s["days_since_tag"])
        without_ci = [
            self._app_ref(facts, a) for a in facts.apps if facts.ci.get(a.id) is None
        ]
        off = [
            self._app_ref(facts, a) for a in facts.apps if a.id not in facts.on_platform
        ]
        by_id = {a.id: a for a in facts.apps}

        def listed(items: list[Any]) -> dict[str, Any]:
            return {"items": items[:ATTENTION], "total": len(items)}

        return {
            "overdue_critical": {
                "items": [
                    self._vuln(facts, audience, by_id[p.app_id], p)
                    for p in overdue[:ATTENTION]
                ],
                "total": len(overdue),
            },
            "stalled_releases": {**listed(stalled), "days": m.STALL_DAYS},
            "without_ci": listed(without_ci),
            "off_platform": listed(off),
        }

    def _scorecard(self, facts: Facts) -> list[dict[str, Any]]:
        rows: list[dict[str, Any]] = []
        for project in facts.projects:
            apps = facts.apps_by_project.get(project.id, [])
            ids = {a.id for a in apps}
            deploys = self._deploys(facts, ids, facts.current)
            cfr = m.change_failure_rate(deploys)
            open_pairs = self._open_pairs(facts, ids, facts.at)
            critical = sum(p.severity == "critical" for p in open_pairs)
            high = sum(p.severity == "high" for p in open_pairs)
            overdue = sum(
                p.severity == "critical" and p.overdue(facts.at) for p in open_pairs
            )
            flags = sum(
                bool(self._stalled(facts, a))
                or facts.ci.get(a.id) is None
                or a.id not in facts.on_platform
                for a in apps
            )
            ok, total = self._gitflow(facts, apps, facts.current)
            rows.append(
                {
                    "project_id": project.id,
                    "project": project.name,
                    "health": m.health(overdue, critical + high, cfr, flags),
                    "apps": len(apps),
                    "deploys": len(deploys),
                    "change_failure_rate": cfr,
                    "lead_time": self._lead(facts, ids, facts.current),
                    "critical": critical,
                    "high": high,
                    "gitflow": m.ratio(ok, total),
                }
            )

        rows.sort(
            key=lambda r: (
                m.HEALTH_ORDER.index(r["health"]),
                -r["critical"],
                -r["high"],
                -(r["change_failure_rate"] or 0),
                r["project"].lower(),
            )
        )

        return rows

    def delivery(self, facts: Facts, page: int, per_page: int) -> dict[str, Any]:
        ids = facts.ids()
        cur = facts.current
        deploys = self._deploys(facts, ids, cur)
        per_day = len(deploys) / cur.days if cur.days else None
        lead = self._lead(facts, ids, cur)
        cfr = m.change_failure_rate(deploys)
        restore = self._restore(facts, ids, cur)

        def sparkline(
            value: Callable[[m.Window], float | None],
        ) -> list[dict[str, Any]]:
            return m.weekly(facts.weeks, value)

        dora = {
            "deploy_frequency": {
                "value": per_day,
                "tier": m.frequency_tier(per_day),
                "weeks": sparkline(lambda w: float(len(self._deploys(facts, ids, w)))),
            },
            "lead_time": {
                "value": lead,
                "tier": m.lead_time_tier(lead),
                "weeks": sparkline(lambda w: self._lead(facts, ids, w)),
            },
            "change_failure_rate": {
                "value": cfr,
                "tier": m.failure_tier(cfr),
                "weeks": sparkline(
                    lambda w: m.change_failure_rate(self._deploys(facts, ids, w))
                ),
            },
            "time_to_restore": {
                "value": restore,
                "tier": m.restore_tier(restore),
                "weeks": sparkline(lambda w: self._restore(facts, ids, w)),
            },
        }

        return {
            "dora": dora,
            "stages": m.stages(self._shipped(facts, ids, cur)),
            "cadence": self._cadence(facts),
            "ci": _page(self._ci(facts), page, per_page),
        }

    def _cadence(self, facts: Facts) -> list[dict[str, Any]]:
        start = datetime.combine(facts.weeks[0], datetime.min.time())
        window = m.Window(start, facts.at + timedelta(seconds=1))
        names = {a.id: a.name for a in facts.apps}
        out: list[dict[str, Any]] = []

        for project in sorted(
            facts.projects,
            key=lambda p: p.name.lower(),
        ):
            ids = facts.ids([project.id])
            releases = sorted(
                (
                    r
                    for r in _among(facts.releases_by_app, ids)
                    if not r.prerelease and not r.draft and window.holds(r.published_at)
                ),
                key=lambda r: r.published_at,
            )
            out.append(
                {
                    "project_id": project.id,
                    "project": project.name,
                    "count": len(releases),
                    "releases": [
                        {"tag": r.tag, "app": names[r.app_id], "at": r.published_at}
                        for r in releases
                    ],
                }
            )

        out.sort(key=lambda r: -r["count"])

        return out

    def _ci(self, facts: Facts) -> list[dict[str, Any]]:
        rows: list[dict[str, Any]] = []

        for app in facts.apps:
            runs = [
                r
                for r in facts.runs_by_app.get(app.id, ())
                if facts.current.holds(r.started_at)
            ]
            rows.append(
                {
                    **self._app_ref(facts, app),
                    "ci": facts.ci.get(app.id),
                    **m.ci_health(runs, facts.default_branch(app)),
                    "open_pull_requests": sum(
                        p.state == "open" for p in facts.pulls_by_app.get(app.id, ())
                    ),
                }
            )

        rows.sort(
            key=lambda r: (
                r["ci"] is None,
                r["success_rate"] if r["success_rate"] is not None else 2,
                r["app"].lower(),
            )
        )

        return rows

    def risk(
        self, facts: Facts, audience: Audience, page: int, per_page: int
    ) -> dict[str, Any]:
        ids = facts.ids()
        open_pairs = self._open_pairs(facts, ids, facts.at)
        severity = dict.fromkeys(m.SEVERITIES, 0)

        for p in open_pairs:
            if p.severity in severity:
                severity[p.severity] += 1

        by_id = {a.id: a for a in facts.apps}
        table = sorted(
            (p for p in open_pairs if p.severity in m.SLA_DAYS),
            key=lambda p: (m.rank(p.severity), p.opened),
        )
        listed = _page(table, page, per_page)
        listed["items"] = [
            self._vuln(facts, audience, by_id[p.app_id], p) for p in listed["items"]
        ]
        listed["redacted"] = any(
            by_id[p.app_id].project_id not in audience.reveal for p in table
        )

        return {
            "severity": severity,
            "sla": m.sla(_among(facts.pairs_by_app, ids), facts.current, facts.at),
            "aging": m.aging(open_pairs, facts.at),
            "vulnerabilities": listed,
            "governance": self._governance(facts, ids),
            "by_team": self._by_team(facts) if audience.compare_teams else None,
        }

    def _state(self, facts: Facts, app: App, pair: m.VulnPair) -> str | None:
        if app.id in facts.fixing:
            return "fix_with_ai_running"

        if any(_fixes(p, pair) for p in facts.fix_pulls.get(app.id, ())):
            return "pr_open"

        if not pair.branch_open:
            return "fixed_awaiting_release"

        if pair.overdue(facts.at):
            return "overdue"

        return None

    def _vuln(
        self, facts: Facts, audience: Audience, app: App, pair: m.VulnPair
    ) -> dict[str, Any]:
        shown = app.project_id in audience.reveal

        return {
            **self._app_ref(facts, app),
            "vuln_id": pair.vuln_id if shown else None,
            "package": pair.package if shown else None,
            "versions": list(pair.versions) if shown else None,
            "severity": pair.severity,
            "open_days": pair.age_days(facts.at),
            "sla_days": m.SLA_DAYS.get(pair.severity),
            "overdue": pair.overdue(facts.at),
            "state": self._state(facts, app, pair),
        }

    def _governance(self, facts: Facts, ids: set[str]) -> dict[str, Any]:
        apps = [a for a in facts.apps if a.id in ids]
        window = facts.current
        subjects = []

        for app in apps:
            snapshot = facts.snapshots.get(app.registry_id) or {}

            for c in snapshot.get("commits") or []:
                day = str((c or {}).get("date") or "")[:10]

                if day and day >= window.start.date().isoformat():
                    subjects.append(str(c.get("subject") or ""))

        conventional, commits = m.conventional_share(subjects)
        deploys = self._deploys(facts, ids, window)
        merged = [p for p in self._merged(facts, ids, window) if m.collected(p)]

        def part(count: int, total: int) -> dict[str, Any]:
            return {"count": count, "total": total, "share": m.ratio(count, total)}

        return {
            "on_platform": part(len(facts.on_platform & ids), len(apps)),
            "protected_branch": part(
                sum(self._protected(facts, a) for a in apps), len(apps)
            ),
            "conventional_commits": part(conventional, commits),
            "with_ci": part(
                sum(facts.ci.get(a.id) is not None for a in apps), len(apps)
            ),
            "deploy_by_tag": part(
                sum(d.release_id is not None for d in deploys), len(deploys)
            ),
            "reviewed": part(sum(bool(p.approved) for p in merged), len(merged)),
        }

    def _by_team(self, facts: Facts) -> list[dict[str, Any]]:
        groups: dict[str | None, list[str]] = {}

        for project in facts.projects:
            groups.setdefault(project.team_id, []).append(project.id)

        out = [
            {
                "team_id": team_id,
                "team": facts.teams.get(team_id or "") if team_id else None,
                "projects": len(project_ids),
                **self._governance(facts, facts.ids(project_ids)),
            }
            for team_id, project_ids in groups.items()
        ]
        out.sort(key=lambda r: (r["team"] is None, (r["team"] or "").lower()))

        return out

    def _collecting(self, facts: Facts, body: dict[str, Any]) -> list[str]:
        """The review-based figures that have no data yet: no pull request merged in the period was read from the code host."""
        if any(m.collected(p) for p in self._merged(facts, facts.ids(), facts.current)):
            return []

        return list(REVIEW_STATS)


def clear_cache() -> None:
    _facts.clear()


def audience_of(
    projects: Sequence[Project],
    role_of: Callable[[Project], str | None],
    compare_teams: bool,
    app_id: str | None = None,
) -> Audience:
    """The caller's audience from their role on each project they reach: package and version for developer and above."""
    return Audience(
        projects=tuple(projects),
        reveal=frozenset(
            p.id
            for p in projects
            if role_of(p) in ("owner", "admin", "maintainer", "deployer", "developer")
        ),
        compare_teams=compare_teams,
        app_id=app_id,
    )
