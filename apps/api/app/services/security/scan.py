"""One app scanned: its lockfiles read from the code host without a clone at the default branch and at the release each scope runs, matched against OSV.dev, the findings kept."""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from sqlalchemy import select

from action_platform.abc.source_host import ReadsRepository
from action_platform.core import rest
from action_platform.core.exception import ActionPlatformError
from action_platform.core.vulnerabilities import (
    Finding,
    Hit,
    Inventory,
    OsvClient,
    Scanner,
    findings,
)
from action_platform.core.vulnerabilities.engines import NpmRegistry
from action_platform.core.vulnerabilities.packages import NPM
from action_platform.core.vulnerabilities.toolchain import Toolchain
from app.core.db.database import Database
from app.core.db.models import App, Deployment, Organization, Project, Release
from app.core.db.models.deployments import SHIPPED_STATUSES
from app.core.shared.clock import now
from app.core.shared.urls import GitUrl
from app.repositories.configuration.config_store import ConfigStore
from app.repositories.integrations.host_budget import (
    QuotaMeter,
    ResponseStore,
    host_key_of,
)
from app.repositories.security import BRANCH, RELEASE, Place, SecurityStore, Seen
from app.repositories.workspace.registry import Registry
from app.schemas import SourceCredentials
from app.services.integrations.hosts.directory import IntegrationsDirectory
from app.services.workspace.host import host_reader, host_refs

NO_LOCKFILE = "no lockfile found"
ENGINE_READS = 200
log = logging.getLogger(__name__)


@dataclass(frozen=True)
class Outcome:
    places: list[Place]
    lockfiles: list[str]
    findings: int
    error: str | None = None
    rate_limited_until: datetime | None = None

    def as_dict(self) -> dict[str, Any]:
        return {
            "places": [p.as_dict() for p in self.places],
            "lockfiles": self.lockfiles,
            "findings": self.findings,
            "error": self.error,
            "rate_limited_until": self.rate_limited_until.isoformat()
            if self.rate_limited_until
            else None,
        }


def deployed(db: Any, app_id: str) -> dict[str, tuple[str, str | None]]:
    """Each scope the app was deployed to and shipped (success, verified or unverified), and the version and tag it runs now."""
    rows = db.execute(
        select(Deployment.stage, Deployment.version, Release.tag)
        .outerjoin(Release, Release.id == Deployment.release_id)
        .where(
            Deployment.app_id == app_id,
            Deployment.status.in_(SHIPPED_STATUSES),
            Deployment.stage.is_not(None),
        )
        .order_by(Deployment.finished_at.desc(), Deployment.started_at.desc())
    )
    out: dict[str, tuple[str, str | None]] = {}

    for stage, version, tag in rows:
        if stage and stage not in out:
            out[stage] = (version, tag)

    return out


def where(app: App, registry: Registry, configs: ConfigStore) -> tuple[str, str, str]:
    """The app's repository on its host (owner/name), its clone URL and its default branch, from the registry; empty when unknown."""
    data = configs.get(app.registry_id) or {}
    repo = str((data.get("source_host") or {}).get("repo") or "")

    try:
        entry = registry.get(app.registry_id)
        url, branch = entry.url, entry.default_branch
    except ActionPlatformError:
        url, branch = "", ""

    if not repo and url:
        repo = GitUrl(url).repo

    return repo, url, branch


def newest_release(db: Any, app_id: str) -> tuple[str, str] | None:
    """The tag and version of the app's newest published release; None when it has none."""
    row = db.execute(
        select(Release.tag, Release.version)
        .where(Release.app_id == app_id, Release.draft.is_(False))
        .order_by(Release.published_at.desc().nullslast(), Release.synced_at.desc())
        .limit(1)
    ).first()

    return (row[0], row[1]) if row else None


def tag_candidates(version: str, tag: str | None) -> list[str]:
    if tag:
        return [tag]

    if not version:
        return []

    return [version] if version.startswith("v") else [f"v{version}", version]


class SecurityScan:
    def __init__(
        self,
        database: Database,
        sealer: Any,
        registry: Registry,
        configs: ConfigStore | None = None,
        osv: OsvClient | None = None,
        npm: NpmRegistry | None = None,
    ) -> None:
        self.database = database
        self.sealer = sealer
        self.registry = registry
        self.configs = configs or ConfigStore(database)
        self.osv = osv or OsvClient()
        self.npm = npm or NpmRegistry()

    def run(self, app_id: str) -> Outcome:
        with self.database.session() as db:
            app = db.get(App, app_id)

            if app is None:
                raise ActionPlatformError(f"no app {app_id}")

            project = db.get(Project, app.project_id)
            organization = db.get(Organization, project.organization_id)
            directory = IntegrationsDirectory(db, self.sealer)
            creds = directory.credentials_for(
                organization.id, directory.app_host_id(organization.id, app)
            )
            credentials = SourceCredentials(**creds.as_dict()) if creds else None
            scopes = deployed(db, app.id)
            latest = newest_release(db, app.id)
            host_key = host_key_of(organization.id, app.source_host_id)

        repo, url, branch = self._where(app, credentials)
        reader = host_reader(credentials, repo)
        at = now()

        if reader is None:
            kind = credentials.kind if credentials else "no connected host"
            return self._failed(
                app.id,
                at,
                f"the platform cannot read {repo or 'the repository'} on {kind}",
            )

        meter = QuotaMeter(self.database, host_key)

        try:
            with rest.transport(
                cache=ResponseStore(self.database, app.id), meter=meter
            ):
                if not branch:
                    branch = host_refs(url, credentials).default_branch or "main"

                read, known = self._read(reader, repo, app, branch, scopes, latest)
                chains = self._toolchains(reader, repo, app, branch)
        except rest.RateLimited as e:
            until = e.reset_at
            return self._failed(
                app.id,
                at,
                "the code host's quota is spent"
                + (f" until {until.isoformat()}" if until else ""),
                until,
            )
        except ActionPlatformError as e:
            return self._failed(app.id, at, f"cannot read {repo}: {e}")
        finally:
            meter.flush()

        lockfiles = sorted({f for _, inv in read for f in inv.lockfiles})

        if not lockfiles:
            return self._failed(app.id, at, NO_LOCKFILE, places=known)

        packages = list({p.key: p for _, inv in read for p in inv.packages}.values())

        try:
            found = findings(packages, self.osv, self._cached)
        except ActionPlatformError as e:
            return self._failed(
                app.id, at, f"OSV.dev did not answer: {e}", places=known
            )

        self._keep(found, at)
        engines = self._engines(app.id, found)
        by_key: dict[tuple[str, str, str], list[Finding]] = {}

        for item in found:
            by_key.setdefault(item.package.key, []).append(item)

        total = 0
        places = [
            (
                place,
                [
                    _seen(
                        pkg,
                        item,
                        engines.get((pkg.name, item.advisory.fix or "")),
                    )
                    for pkg in inventory.packages
                    for item in by_key.get(pkg.key, ())
                ],
            )
            for place, inventory in read
        ]

        with self.database.session() as db:
            store = SecurityStore(db)

            for place, seen in merged_dev(places):
                total += len(seen)
                store.apply(app.id, place, seen, at)

            store.forget_places(app.id, known, at)
            store.scanned(app.id, at, known, lockfiles, None, chains)
            db.commit()

        return Outcome(known, lockfiles, total)

    def _where(
        self, app: App, credentials: SourceCredentials | None
    ) -> tuple[str, str, str]:
        return where(app, self.registry, self.configs)

    def _roots(self, app: App) -> list[str]:
        try:
            components = self.configs.config_of(app.registry_id).components
        except ActionPlatformError:
            return [""]

        return [""] + [
            c.path.strip("/")
            for c in components.values()
            if c.path and c.path.strip("/") not in ("", ".")
        ]

    def _toolchains(
        self, reader: ReadsRepository, repo: str, app: App, branch: str
    ) -> list[Toolchain]:
        try:
            return Scanner(reader, repo).toolchains(branch, self._roots(app))
        except ActionPlatformError as e:
            log.info("toolchain of %s not read: %s", app.id, e)

            return []

    def _read(
        self,
        reader: ReadsRepository,
        repo: str,
        app: App,
        branch: str,
        scopes: dict[str, tuple[str, str | None]],
        latest: tuple[str, str] | None = None,
    ) -> tuple[list[tuple[Place, Inventory]], list[Place]]:
        """What each place holds; a scope whose release cannot be read is still known, so its findings are neither refreshed nor fixed. The newest release is read too, to tell a released fix from a merged one."""
        scanner = Scanner(reader, repo)
        roots = self._roots(app)
        main = Place("branch", branch, branch)
        seen: dict[str, Inventory] = {branch: scanner.inventory(branch, roots)}

        def at(ref: str) -> Inventory:
            if ref not in seen:
                seen[ref] = scanner.inventory(ref, roots)

            return seen[ref]

        read = [(main, seen[branch])]
        known = [main]

        for scope, (version, tag) in sorted(scopes.items()):
            candidates = tag_candidates(version, tag)
            place = Place("scope", scope, candidates[0] if candidates else "", version)
            known.append(place)

            for ref in candidates:
                inventory = at(ref)

                if inventory.lockfiles:
                    read.append((Place("scope", scope, ref, version), inventory))
                    break

        if latest is not None:
            tag, version = latest
            inventory = at(tag)

            if inventory.lockfiles:
                place = Place(RELEASE, "latest", tag, version)
                read.append((place, inventory))
                known.append(place)

        return read, known

    def _engines(
        self, app_id: str, found: list[Finding]
    ) -> dict[tuple[str, str], dict[str, str]]:
        """The `engines` of each npm fixed version: kept from an earlier scan, else read from the registry, at most ENGINE_READS a scan."""
        wanted = {
            (f.package.name, f.advisory.fix)
            for f in found
            if f.package.ecosystem == NPM and f.advisory.fix
        }

        if not wanted:
            return {}

        with self.database.session() as db:
            known = SecurityStore(db).fix_engines(app_id)

        out = {k: known[k] for k in wanted if k in known}

        for name, fix in sorted(wanted - set(out))[:ENGINE_READS]:
            engines = self.npm.engines(name, fix)

            if engines is not None:
                out[(name, fix)] = engines

        return out

    def _cached(self, hit: Hit) -> dict[str, Any] | None:
        with self.database.session() as db:
            row = SecurityStore(db).record(hit.id)

            if row is None or (hit.modified and row.modified != hit.modified):
                return None

            return json.loads(row.data)

    def _keep(self, found: list[Finding], at: datetime) -> None:
        records = {f.advisory.osv_id: f for f in found}

        if not records:
            return

        with self.database.session() as db:
            store = SecurityStore(db)

            for osv_id, item in records.items():
                row = store.record(osv_id)

                if row is None or row.modified != item.advisory.modified:
                    store.keep_record(osv_id, item.advisory.modified, item.record, at)

            db.commit()

    def _failed(
        self,
        app_id: str,
        at: datetime,
        error: str,
        until: datetime | None = None,
        places: list[Place] | None = None,
    ) -> Outcome:
        with self.database.session() as db:
            SecurityStore(db).scanned(app_id, at, places or [], [], error)
            db.commit()

        log.info("security scan of %s: %s", app_id, error)

        return Outcome(places or [], [], 0, error, until)


def merged_dev(
    places: list[tuple[Place, list[Seen]]],
) -> list[tuple[Place, list[Seen]]]:
    """A development dependency ships in no release, so a scope or release does not keep it open once the default branch no longer has it."""
    branch = {
        (s.package, s.vuln_id)
        for place, seen in places
        if place.kind == BRANCH
        for s in seen
    }

    return [
        (
            place,
            seen
            if place.kind == BRANCH
            else [
                s for s in seen if s.dev is not True or (s.package, s.vuln_id) in branch
            ],
        )
        for place, seen in places
    ]


def _seen(pkg: Any, item: Finding, engines: dict[str, str] | None = None) -> Seen:
    a = item.advisory

    return Seen(
        ecosystem=pkg.ecosystem,
        package=pkg.name,
        package_version=pkg.version,
        manifest=pkg.manifest,
        direct=pkg.direct,
        path=pkg.path,
        vuln_id=a.id,
        osv_id=a.osv_id,
        aliases=a.aliases,
        summary=a.summary,
        severity=a.severity,
        score=a.score,
        fix=a.fix,
        references=a.references,
        dev=pkg.dev,
        fix_engines=engines,
    )
