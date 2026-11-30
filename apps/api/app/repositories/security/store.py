"""Findings, OSV records, the last scan of each app and the accepted risks, on one session."""

from __future__ import annotations

import json
import uuid
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from sqlalchemy import or_, select
from sqlalchemy.orm import Session as DbSession

from action_platform.core.vulnerabilities.toolchain import Toolchain
from app.core.db.models import (
    AcceptedRisk,
    SecurityScan,
    VulnerabilityFinding,
    VulnerabilityRecord,
)

BRANCH = "branch"
SCOPE = "scope"
RELEASE = "release"


@dataclass(frozen=True)
class Place:
    """Where a scan read an app: `branch` (the default branch), `scope` (the release a scope runs) or `release` (the newest release, which tells whether a fix is released yet)."""

    kind: str
    name: str
    ref: str
    version: str | None = None

    def as_dict(self) -> dict[str, Any]:
        out: dict[str, Any] = {"kind": self.kind, "name": self.name, "ref": self.ref}

        if self.version is not None:
            out["version"] = self.version

        return out


@dataclass(frozen=True)
class Seen:
    ecosystem: str
    package: str
    package_version: str
    manifest: str
    direct: bool | None
    path: tuple[str, ...] | None
    vuln_id: str
    osv_id: str
    aliases: tuple[str, ...]
    summary: str
    severity: str
    score: float | None
    fix: str | None
    references: tuple[str, ...]
    dev: bool | None = None
    fix_engines: dict[str, str] | None = None

    @property
    def key(self) -> tuple[str, str, str, str]:
        return (self.ecosystem, self.package, self.package_version, self.vuln_id)


class SecurityStore:
    def __init__(self, db: DbSession) -> None:
        self.db = db

    def open_branch_findings(self, app_id: str) -> list[VulnerabilityFinding]:
        """The findings on the app's default branch that no fix closed yet."""
        return list(
            self.db.scalars(
                select(VulnerabilityFinding).where(
                    VulnerabilityFinding.app_id == app_id,
                    VulnerabilityFinding.ref_kind == "branch",
                    VulnerabilityFinding.fixed_at.is_(None),
                )
            )
        )

    def record(self, id: str) -> VulnerabilityRecord | None:
        return self.db.get(VulnerabilityRecord, id)

    def keep_record(
        self, id: str, modified: str | None, data: dict[str, Any], at: datetime
    ) -> None:
        row = self.db.get(VulnerabilityRecord, id)

        if row is None:
            row = VulnerabilityRecord(id=id)
            self.db.add(row)

        row.modified = modified
        row.data = json.dumps(data)
        row.fetched_at = at

    def apply(
        self, app_id: str, place: Place, seen: Sequence[Seen], at: datetime
    ) -> None:
        """What one place holds now: rows seen again are refreshed, new ones opened, the ones no longer there fixed."""
        rows = {
            (r.ecosystem, r.package, r.package_version, r.vuln_id): r
            for r in self.db.scalars(
                select(VulnerabilityFinding).where(
                    VulnerabilityFinding.app_id == app_id,
                    VulnerabilityFinding.ref_kind == place.kind,
                    VulnerabilityFinding.ref_name == place.name,
                )
            )
        }
        current = {s.key: s for s in seen}

        for key, found in current.items():
            row = rows.get(key)

            if row is None:
                row = VulnerabilityFinding(
                    id=str(uuid.uuid4()),
                    app_id=app_id,
                    ref_kind=place.kind,
                    ref_name=place.name,
                    ecosystem=found.ecosystem,
                    package=found.package,
                    package_version=found.package_version,
                    vuln_id=found.vuln_id,
                    first_seen_at=at,
                )
                self.db.add(row)
            elif row.fixed_at is not None:
                row.fixed_at = None
                row.first_seen_at = at

            row.ref = place.ref
            row.version = place.version
            row.manifest = found.manifest
            row.direct = found.direct
            row.dev = found.dev
            row.fix_engines = (
                json.dumps(found.fix_engines) if found.fix_engines is not None else None
            )
            row.dep_path = json.dumps(list(found.path or ()))
            row.osv_id = found.osv_id
            row.aliases = json.dumps(list(found.aliases))
            row.summary = found.summary
            row.severity = found.severity
            row.score = found.score
            row.fix = found.fix
            row.references = json.dumps(list(found.references))
            row.last_seen_at = at

        for key, row in rows.items():
            if key not in current and row.fixed_at is None:
                row.fixed_at = at

    def forget_places(self, app_id: str, keep: Iterable[Place], at: datetime) -> None:
        """Places the app no longer has (a scope gone, a branch renamed): their open rows are fixed."""
        wanted = {(p.kind, p.name) for p in keep}

        for row in self.db.scalars(
            select(VulnerabilityFinding).where(
                VulnerabilityFinding.app_id == app_id,
                VulnerabilityFinding.fixed_at.is_(None),
            )
        ):
            if (row.ref_kind, row.ref_name) not in wanted:
                row.fixed_at = at

    def scanned(
        self,
        app_id: str,
        at: datetime,
        places: Sequence[Place],
        lockfiles: Sequence[str],
        error: str | None,
        toolchains: Sequence[Toolchain] | None = None,
    ) -> None:
        row = self.db.get(SecurityScan, app_id)

        if row is None:
            row = SecurityScan(app_id=app_id)
            self.db.add(row)

        row.scanned_at = at
        row.refs = json.dumps([p.as_dict() for p in places])
        row.lockfiles = json.dumps(list(lockfiles))

        if toolchains is not None:
            row.toolchain = json.dumps([t.as_dict() for t in toolchains])
        row.error = error

    def fix_engines(self, app_id: str) -> dict[tuple[str, str], dict[str, str]]:
        """The `engines` kept per (package, fixed version) on the app's rows."""
        out: dict[tuple[str, str], dict[str, str]] = {}

        for row in self.db.scalars(
            select(VulnerabilityFinding).where(
                VulnerabilityFinding.app_id == app_id,
                VulnerabilityFinding.fix_engines.is_not(None),
            )
        ):
            try:
                value = json.loads(row.fix_engines or "")
            except ValueError:
                continue

            if row.fix and isinstance(value, dict):
                out[(row.package, row.fix)] = value

        return out

    def toolchains(self, scan: SecurityScan | None) -> list[Toolchain]:
        try:
            rows = json.loads(scan.toolchain or "[]") if scan else []
        except ValueError:
            return []

        return [Toolchain.from_dict(r) for r in rows if isinstance(r, dict)]

    def scans(self, app_ids: Sequence[str]) -> dict[str, SecurityScan]:
        if not app_ids:
            return {}

        return {
            r.app_id: r
            for r in self.db.scalars(
                select(SecurityScan).where(SecurityScan.app_id.in_(app_ids))
            )
        }

    def findings(
        self, app_ids: Sequence[str], since: datetime | None = None
    ) -> list[VulnerabilityFinding]:
        """Open rows, and with `since` the rows fixed after it too."""
        if not app_ids:
            return []

        query = select(VulnerabilityFinding).where(
            VulnerabilityFinding.app_id.in_(app_ids),
            VulnerabilityFinding.ref_kind != RELEASE,
        )

        if since is None:
            query = query.where(VulnerabilityFinding.fixed_at.is_(None))
        else:
            query = query.where(
                or_(
                    VulnerabilityFinding.fixed_at.is_(None),
                    VulnerabilityFinding.fixed_at >= since,
                    VulnerabilityFinding.first_seen_at >= since,
                )
            )

        return list(self.db.scalars(query))

    def every_finding(self, app_ids: Sequence[str]) -> list[VulnerabilityFinding]:
        """Every row of the branch and the scopes, open or fixed."""
        if not app_ids:
            return []

        return list(
            self.db.scalars(
                select(VulnerabilityFinding).where(
                    VulnerabilityFinding.app_id.in_(app_ids),
                    VulnerabilityFinding.ref_kind != RELEASE,
                )
            )
        )

    def released(self, app_ids: Sequence[str]) -> dict[str, tuple[str, set[str]]]:
        """Per app whose newest release was read: its tag and the vulnerabilities still open in it."""
        out: dict[str, tuple[str, set[str]]] = {}

        for app_id, scan in self.scans(app_ids).items():
            place = next(
                (
                    p
                    for p in json.loads(scan.refs or "[]")
                    if isinstance(p, dict) and p.get("kind") == RELEASE
                ),
                None,
            )

            if place and place.get("ref"):
                out[app_id] = (str(place["ref"]), set())

        if not out:
            return out

        for row in self.db.scalars(
            select(VulnerabilityFinding).where(
                VulnerabilityFinding.app_id.in_(list(out)),
                VulnerabilityFinding.ref_kind == RELEASE,
                VulnerabilityFinding.fixed_at.is_(None),
            )
        ):
            out[row.app_id][1].add(row.vuln_id)

        return out

    def open_transitive_findings(self, app_id: str) -> list[VulnerabilityFinding]:
        """The findings on the app's default branch, on a transitive dependency, that no fix closed yet."""
        return list(
            self.db.scalars(
                select(VulnerabilityFinding).where(
                    VulnerabilityFinding.app_id == app_id,
                    VulnerabilityFinding.ref_kind == "branch",
                    VulnerabilityFinding.fixed_at.is_(None),
                    VulnerabilityFinding.direct.is_(False),
                )
            )
        )

    def risks(self, project_id: str) -> list[AcceptedRisk]:
        return list(
            self.db.scalars(
                select(AcceptedRisk).where(AcceptedRisk.project_id == project_id)
            )
        )

    def accept(
        self,
        project_id: str,
        app_id: str | None,
        vuln_id: str,
        reason: str,
        until: datetime | None,
        by: str | None,
        by_user_id: str | None,
    ) -> AcceptedRisk:
        row = self.db.scalar(
            select(AcceptedRisk).where(
                AcceptedRisk.project_id == project_id,
                AcceptedRisk.vuln_id == vuln_id,
                AcceptedRisk.app_id.is_(None)
                if app_id is None
                else AcceptedRisk.app_id == app_id,
            )
        )

        if row is None:
            row = AcceptedRisk(
                id=str(uuid.uuid4()),
                project_id=project_id,
                app_id=app_id,
                vuln_id=vuln_id,
            )
            self.db.add(row)

        row.reason = reason
        row.until = until
        row.by = by
        row.by_user_id = by_user_id
        self.db.flush()

        return row

    def revoke(self, project_id: str, vuln_id: str, app_id: str | None) -> int:
        rows = list(
            self.db.scalars(
                select(AcceptedRisk).where(
                    AcceptedRisk.project_id == project_id,
                    AcceptedRisk.vuln_id == vuln_id,
                    AcceptedRisk.app_id.is_(None)
                    if app_id is None
                    else AcceptedRisk.app_id == app_id,
                )
            )
        )

        for row in rows:
            self.db.delete(row)

        return len(rows)
