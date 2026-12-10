"""Publishing a version: size, digest, semver above the last one, safe paths, the manifest of its kind, the quality gate and the quota; and yanking one."""

from __future__ import annotations

from dataclasses import dataclass, field

from action_platform.core.hub.lint import Report, lint
from action_platform.core.hub.lint.context import Context
from action_platform.core.release.versioning import Version
from app.core.db import DbSession
from app.core.errors import Conflict, Invalid
from app.modules.hub.models import HubItem, HubVersion, Kind
from app.modules.hub.repositories import Release, digest
from app.modules.hub.schemas import ManifestError, manifest_of
from app.modules.hub.services.audit import HubAudit
from app.modules.hub.services.catalog import HubCatalog
from app.modules.hub.services.errors import QualityRejected, QuotaExceeded, TooLarge
from app.modules.hub.services.packages import unpack
from app.modules.hub.services.policy import Policy


@dataclass(frozen=True)
class Upload:
    version: str
    content: bytes
    changelog: str = ""
    targets: list[str] = field(default_factory=list)
    sha256: str | None = None


@dataclass(frozen=True)
class Outcome:
    version: HubVersion
    report: Report


class HubPublisher:
    def __init__(
        self, db: DbSession, catalog: HubCatalog, policy: Policy | None = None
    ) -> None:
        self.catalog = catalog
        self.policy = policy or Policy()
        self.audit = HubAudit(db)

    def publish(self, item: HubItem, upload: Upload, user_id: str | None) -> Outcome:
        kind = Kind(item.kind)
        version = self._semver(upload.version)
        previous = self._last(item)

        if previous is not None and version <= previous:
            raise Conflict(f"version {version} must be greater than {previous}")

        limit = self.policy.limit(kind)

        if len(upload.content) > limit:
            raise TooLarge(f"a {kind.value} version is at most {limit} bytes")

        sha256 = digest(upload.content)

        if upload.sha256 is not None and upload.sha256 != sha256:
            raise Invalid(f"sha256 mismatch: the content is {sha256}")

        package = unpack(upload.content, limit)
        report = lint(
            kind.value,
            package,
            self.policy.minimum_for(item.organization_id),
            item.slug,
            str(previous) if previous else None,
        )

        if not report.accepted:
            raise QualityRejected(
                f"the package scored {report.score}, below the minimum {report.minimum}"
                if not report.hard_failures
                else "the package fails the quality gate",
                report.to_dict(),
            )

        manifest = self._manifest(kind, package, str(version))
        self._within_quota(item.organization_id, sha256, len(upload.content))
        row = self.catalog.versions.create(
            item.id,
            Release(
                version=str(version),
                changelog=upload.changelog,
                targets=list(upload.targets),
                manifest=manifest,
                quality_score=report.score,
                quality_report=report.to_dict(),
                ruleset_version=report.ruleset_version,
            ),
            upload.content,
            user_id,
        )
        self.audit.published(item, row, user_id)

        return Outcome(row, report)

    def yank(self, item: HubItem, version: str, user_id: str | None) -> HubVersion:
        row = self.catalog.version(item, version)

        if row.yanked_at is not None:
            return row

        row = self.catalog.versions.yank(row)
        self.audit.yanked(item, row, user_id)

        return row

    def _last(self, item: HubItem) -> Version | None:
        published = [
            Version.parse(row.version)
            for row in self.catalog.history(item)
            if Version.is_valid(row.version)
        ]

        return max(published, default=None)

    @staticmethod
    def _semver(text: str) -> Version:
        if not Version.is_valid(text):
            raise Invalid(f"{text!r} is not a semantic version")

        return Version.parse(text)

    @staticmethod
    def _manifest(kind: Kind, package: dict[str, bytes], version: str) -> dict:
        try:
            manifest = manifest_of(kind, Context.build(kind.value, package).manifest)
        except ManifestError as error:
            raise Invalid(str(error)) from error

        if manifest.version is not None and manifest.version.lstrip("v") != version:
            raise Invalid(
                f"the manifest says version {manifest.version}, the upload {version}"
            )

        return manifest.model_dump(exclude_none=True)

    def _within_quota(self, organization_id: str, sha256: str, size: int) -> None:
        blobs = self.catalog.blobs
        added = 0 if blobs.exists(sha256) else size
        quota = self.policy.quota_for(organization_id)

        if blobs.used(organization_id) + added > quota:
            raise QuotaExceeded(
                f"the organization's hub quota of {quota} bytes would be exceeded"
            )
