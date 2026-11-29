"""The management dashboard's formulas over plain rows: periods and weeks, DORA metrics and tiers, lead time by stage, CI health, vulnerability SLA and aging."""

from __future__ import annotations

import statistics
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Any

from action_platform.core.flow import gitflow
from action_platform.core.flow.gitflow import Rules

PERIODS = (7, 30, 90)
WEEKS = 12
STALL_DAYS = 7
SLA_DAYS = {"critical": 7, "high": 30}
AGING = (("0-7", 0, 7), ("8-30", 8, 30), ("31-90", 31, 90), ("90+", 91, None))
SEVERITIES = ("critical", "high", "medium", "low")
SHIPPED = ("success", "verified", "unverified")
FAILED = ("failure", "rolled_back")
COUNTED = SHIPPED + FAILED
CI_RED = ("failure", "unstable")
CI_FINISHED = ("success", *CI_RED)
HOUR = 3600.0
DAY = 24 * HOUR
TIERS = ("elite", "high", "medium", "low")


@dataclass(frozen=True)
class Window:
    start: datetime
    end: datetime

    def holds(self, moment: datetime | None) -> bool:
        return moment is not None and self.start <= moment < self.end

    @property
    def days(self) -> float:
        return (self.end - self.start).total_seconds() / DAY


def windows(period: int, at: datetime) -> tuple[Window, Window]:
    """The last `period` days up to `at`, and the `period` days before them."""
    span = timedelta(days=period)

    return Window(at - span, at), Window(at - 2 * span, at - span)


def week_starts(at: datetime, weeks: int = WEEKS) -> list[date]:
    """The Mondays of the last `weeks` weeks, the current one last."""
    monday = at.date() - timedelta(days=at.weekday())

    return [monday - timedelta(weeks=weeks - 1 - i) for i in range(weeks)]


def week_window(start: date) -> Window:
    begin = datetime.combine(start, datetime.min.time())

    return Window(begin, begin + timedelta(days=7))


def median(values: Iterable[float]) -> float | None:
    found = list(values)

    return float(statistics.median(found)) if found else None


def delta(current: float | None, previous: float | None) -> float | None:
    if current is None or previous is None:
        return None

    return current - previous


def moment_of(row: Any) -> datetime | None:
    return row.finished_at or row.started_at


def counted(deploys: Iterable[Any], window: Window) -> list[Any]:
    """The production deployments that ended in `window` and count: shipped, failed or rolled back."""
    return [d for d in deploys if d.status in COUNTED and window.holds(moment_of(d))]


def change_failure_rate(deploys: Sequence[Any]) -> float | None:
    """Failed or rolled-back deployments over every counted one."""
    if not deploys:
        return None

    return sum(d.status in FAILED for d in deploys) / len(deploys)


def restore_seconds(deploys: Iterable[Any], window: Window) -> list[float]:
    """For each run of failures of one app on one scope that starts in `window`: from its first failure to the next shipped deployment there."""
    lanes: dict[tuple[str, str], list[Any]] = {}

    for d in deploys:
        if d.status in COUNTED and moment_of(d) is not None:
            lanes.setdefault((d.app_id, d.stage or ""), []).append(d)

    out = []

    for rows in lanes.values():
        rows.sort(key=moment_of)
        failed_at: datetime | None = None

        for d in rows:
            at = moment_of(d)

            if d.status in FAILED:
                failed_at = failed_at or at
            elif failed_at is not None:
                if window.holds(failed_at):
                    out.append((at - failed_at).total_seconds())

                failed_at = None

    return out


def frequency_tier(per_day: float | None) -> str | None:
    if per_day is None:
        return None

    if per_day >= 1:
        return "elite"

    if per_day >= 1 / 7:
        return "high"

    if per_day >= 1 / 30:
        return "medium"

    return "low"


def lead_time_tier(seconds: float | None) -> str | None:
    if seconds is None:
        return None

    if seconds < DAY:
        return "elite"

    if seconds < 7 * DAY:
        return "high"

    if seconds < 30 * DAY:
        return "medium"

    return "low"


def failure_tier(rate: float | None) -> str | None:
    if rate is None:
        return None

    if rate <= 0.15:
        return "elite"

    if rate <= 0.30:
        return "high"

    if rate <= 0.45:
        return "medium"

    return "low"


def restore_tier(seconds: float | None) -> str | None:
    if seconds is None:
        return None

    if seconds < HOUR:
        return "elite"

    if seconds < DAY:
        return "high"

    if seconds < 7 * DAY:
        return "medium"

    return "low"


@dataclass(frozen=True)
class Shipped:
    """A release's first shipped production deployment and the pull requests it carried."""

    app_id: str
    at: datetime
    pulls: tuple[Any, ...]


def release_pulls(
    releases: Sequence[Any], pulls: Sequence[Any], rules: Rules | None = None
) -> dict[str, list[Any]]:
    """Per release id: the merged pull requests between the previous release of its app and component and it, promotions left out."""
    rules = rules or gitflow.current()
    by_lane: dict[tuple[str, str], list[Any]] = {}

    for r in releases:
        if r.published_at is not None and not r.draft:
            by_lane.setdefault((r.app_id, r.component or ""), []).append(r)

    merged: dict[str, list[Any]] = {}

    for p in pulls:
        if p.merged_at is not None and not rules.promotes(p.head):
            merged.setdefault(p.app_id, []).append(p)

    out: dict[str, list[Any]] = {}

    for (app_id, _), rows in by_lane.items():
        rows.sort(key=lambda r: r.published_at)
        previous: datetime | None = None

        for r in rows:
            out[r.id] = [
                p
                for p in merged.get(app_id, [])
                if p.merged_at <= r.published_at
                and (previous is None or p.merged_at > previous)
            ]
            previous = r.published_at

    return out


def first_shipped(deploys: Iterable[Any]) -> dict[str, tuple[str, datetime]]:
    """Per release id: its app and when a production deployment of it first shipped."""
    out: dict[str, tuple[str, datetime]] = {}

    for d in deploys:
        at = moment_of(d)

        if d.release_id is None or d.status not in SHIPPED or at is None:
            continue

        known = out.get(d.release_id)

        if known is None or at < known[1]:
            out[d.release_id] = (d.app_id, at)

    return out


def shipped_in(
    first: dict[str, tuple[str, datetime]],
    carried: dict[str, list[Any]],
    window: Window,
) -> list[Shipped]:
    return [
        Shipped(app_id, at, tuple(carried.get(release_id, [])))
        for release_id, (app_id, at) in first.items()
        if window.holds(at)
    ]


def collected(pull: Any) -> bool:
    return pull.reviewed_at is not None


def lead_seconds(shipped: Iterable[Shipped]) -> list[float]:
    """Per release shipped: from the first commit of the pull requests it carried to its first production deployment; releases whose pull requests were not read yet are left out."""
    out = []

    for s in shipped:
        starts = [
            p.first_commit_at for p in s.pulls if collected(p) and p.first_commit_at
        ]

        if starts:
            out.append(max(0.0, (s.at - min(starts)).total_seconds()))

    return out


STAGES = ("code_to_pr", "review_wait", "ci_and_merge", "merge_to_prod")


def stages(shipped: Iterable[Shipped]) -> dict[str, float | None]:
    """Median seconds per stage over the pull requests of the releases shipped: first commit to opened, opened to first review (none when merged unreviewed), review (or opening) to merge, merge to production."""
    found: dict[str, list[float]] = {s: [] for s in STAGES}

    def span(a: datetime | None, b: datetime | None) -> float | None:
        return max(0.0, (b - a).total_seconds()) if a and b else None

    for s in shipped:
        for p in s.pulls:
            if not collected(p):
                continue

            reviewed = (
                p.first_review_at
                if p.first_review_at and p.first_review_at <= p.merged_at
                else None
            )
            parts = {
                "code_to_pr": span(p.first_commit_at, p.created_at),
                "review_wait": span(p.created_at, reviewed) if reviewed else 0.0,
                "ci_and_merge": span(reviewed or p.created_at, p.merged_at),
                "merge_to_prod": span(p.merged_at, s.at),
            }

            for name, value in parts.items():
                if value is not None:
                    found[name].append(value)

    return {name: median(values) for name, values in found.items()}


def weekly(
    starts: Sequence[date], value: Callable[[Window], float | None]
) -> list[dict[str, Any]]:
    return [{"start": s, "value": value(week_window(s))} for s in starts]


def ci_health(runs: Sequence[Any], default_branch: str) -> dict[str, Any]:
    """Success rate and median duration of the finished runs, and how many times the default branch turned red."""
    finished = [r for r in runs if r.status in CI_FINISHED]
    durations = [r.duration_ms for r in finished if r.duration_ms is not None]
    lane = sorted(
        (r for r in finished if r.branch == default_branch and r.started_at),
        key=lambda r: (r.started_at, r.number),
    )
    red = 0
    was_red = False

    for r in lane:
        now_red = r.status in CI_RED
        red += now_red and not was_red
        was_red = now_red

    return {
        "runs": len(finished),
        "success_rate": sum(r.status == "success" for r in finished) / len(finished)
        if finished
        else None,
        "median_duration_ms": median(durations),
        "default_branch_red": red,
    }


@dataclass
class VulnPair:
    """One vulnerability of one app in what its production scopes run, runtime dependencies only."""

    app_id: str
    vuln_id: str
    severity: str
    package: str
    versions: tuple[str, ...]
    opened: datetime
    fixed: datetime | None
    fix: str | None
    branch_open: bool

    def open_at(self, at: datetime) -> bool:
        return self.opened <= at and (self.fixed is None or self.fixed > at)

    def age_days(self, at: datetime) -> int:
        return max(0, (at - self.opened).days)

    def overdue(self, at: datetime) -> bool:
        limit = SLA_DAYS.get(self.severity)

        return limit is not None and self.fixed is None and self.age_days(at) > limit

    def within_sla(self) -> bool | None:
        limit = SLA_DAYS.get(self.severity)

        if limit is None or self.fixed is None:
            return None

        return (self.fixed - self.opened) <= timedelta(days=limit)


def rank(severity: str) -> int:
    return SEVERITIES.index(severity) if severity in SEVERITIES else len(SEVERITIES)


def vuln_pairs(rows: Iterable[Any], production: dict[str, set[str]]) -> list[VulnPair]:
    """Production findings folded per app and vulnerability: opened when first seen there, fixed when every production scope runs a release without it; `branch_open` while the default branch still has it."""
    prod: dict[tuple[str, str], list[Any]] = {}
    branch: dict[tuple[str, str], list[Any]] = {}

    for r in rows:
        key = (r.app_id, r.vuln_id)

        if r.ref_kind == "branch":
            branch.setdefault(key, []).append(r)
        elif (
            r.ref_kind == "scope"
            and r.dev is not True
            and r.ref_name in production.get(r.app_id, set())
        ):
            prod.setdefault(key, []).append(r)

    out = []

    for (app_id, vuln_id), found in prod.items():
        open_rows = [r for r in found if r.fixed_at is None]
        packages = sorted({r.package for r in found})
        fixes = sorted({r.fix for r in found if r.fix})
        out.append(
            VulnPair(
                app_id=app_id,
                vuln_id=vuln_id,
                severity=min((r.severity for r in found), key=rank),
                package=max(packages, key=lambda p: sum(r.package == p for r in found)),
                versions=tuple(
                    sorted({r.package_version for r in (open_rows or found)})
                ),
                opened=min(r.first_seen_at for r in found),
                fixed=None if open_rows else max(r.fixed_at for r in found),
                fix=fixes[-1] if fixes else None,
                branch_open=any(
                    r.fixed_at is None for r in branch.get((app_id, vuln_id), [])
                ),
            )
        )

    return out


def aging(pairs: Iterable[VulnPair], at: datetime) -> list[dict[str, Any]]:
    counts = {label: 0 for label, _, _ in AGING}

    for p in pairs:
        if not p.open_at(at):
            continue

        days = p.age_days(at)

        for label, low, high in AGING:
            if days >= low and (high is None or days <= high):
                counts[label] += 1

                break

    return [{"bucket": label, "count": counts[label]} for label, _, _ in AGING]


def sla(
    pairs: Iterable[VulnPair], window: Window, at: datetime
) -> list[dict[str, Any]]:
    """Per severity with a deadline: the ones fixed in `window` and how many of them within it, and the open ones past it."""
    found = list(pairs)
    out = []

    for severity, days in SLA_DAYS.items():
        mine = [p for p in found if p.severity == severity]
        fixed = [p for p in mine if p.fixed is not None and window.holds(p.fixed)]
        out.append(
            {
                "severity": severity,
                "days": days,
                "fixed": len(fixed),
                "within": sum(bool(p.within_sla()) for p in fixed),
                "open": sum(p.fixed is None for p in mine),
                "overdue": sum(p.overdue(at) for p in mine),
            }
        )

    return out


def conventional_share(
    subjects: Iterable[str], rules: Rules | None = None
) -> tuple[int, int]:
    rules = rules or gitflow.current()
    found = [s for s in subjects if s]

    return sum(rules.check_commit(s) is None for s in found), len(found)


def gitflow_share(
    pulls: Iterable[Any],
    default_branch: str,
    has_develop: bool,
    rules: Rules | None = None,
) -> tuple[int, int]:
    """Merged pull requests whose branch is git-flow and that merged where the rules allow."""
    rules = rules or gitflow.current()
    found = list(pulls)
    ok = sum(
        rules.check_branch(p.head) is None
        and (
            p.head in rules.protected
            or rules.check_target(p.head, p.base, default_branch, has_develop) is None
        )
        for p in found
    )

    return ok, len(found)


def ratio(part: int, whole: int) -> float | None:
    return part / whole if whole else None


def health(
    overdue_critical: int, open_critical_high: int, cfr: float | None, flags: int
) -> str:
    """at_risk: a critical vulnerability past its deadline or more than 30% of changes failing; attention: any critical or high open, more than 15% failing, or a stalled release, an app without CI or off the platform; else healthy."""
    if overdue_critical or (cfr is not None and cfr > 0.30):
        return "at_risk"

    if open_critical_high or (cfr is not None and cfr > 0.15) or flags:
        return "attention"

    return "healthy"


HEALTH_ORDER = ("at_risk", "attention", "healthy")
