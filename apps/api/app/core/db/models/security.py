"""Known vulnerabilities in the apps' dependencies: OSV records, what each scan found where, each app's last scan, the risks accepted."""

from datetime import datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db.models.base import KEY, SHORT, Base, now
from app.core.db.models.projects import App, Project


class VulnerabilityRecord(Base):
    """An OSV record as last fetched; fetched again only when OSV reports a newer `modified`."""

    __tablename__ = "vulnerability"

    id: Mapped[str] = mapped_column(SHORT, primary_key=True)
    modified: Mapped[str | None] = mapped_column(SHORT)
    data: Mapped[str] = mapped_column(Text, nullable=False)
    fetched_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=now, server_default=func.now()
    )


class VulnerabilityFinding(Base):
    """One vulnerability of one package version in one place of an app: its default branch or what one scope runs."""

    __tablename__ = "vulnerability_finding"
    __table_args__ = (
        UniqueConstraint(
            "app_id",
            "ref_kind",
            "ref_name",
            "ecosystem",
            "package",
            "package_version",
            "vuln_id",
            name="uq_vulnerability_finding",
        ),
        Index("ix_vulnerability_finding_app_fixed", "app_id", "fixed_at"),
    )

    id: Mapped[str] = mapped_column(KEY, primary_key=True)
    app_id: Mapped[str] = mapped_column(
        KEY, ForeignKey("app.id", ondelete="CASCADE"), nullable=False
    )
    ref_kind: Mapped[str] = mapped_column(SHORT, nullable=False)
    ref_name: Mapped[str] = mapped_column(SHORT, nullable=False)
    ref: Mapped[str] = mapped_column(SHORT, nullable=False)
    version: Mapped[str | None] = mapped_column(SHORT)
    ecosystem: Mapped[str] = mapped_column(SHORT, nullable=False)
    package: Mapped[str] = mapped_column(SHORT, nullable=False)
    package_version: Mapped[str] = mapped_column(SHORT, nullable=False)
    manifest: Mapped[str] = mapped_column(Text, nullable=False, default="")
    direct: Mapped[bool | None] = mapped_column(Boolean)
    dev: Mapped[bool | None] = mapped_column(Boolean)
    dep_path: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    vuln_id: Mapped[str] = mapped_column(SHORT, nullable=False)
    osv_id: Mapped[str] = mapped_column(SHORT, nullable=False)
    aliases: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    summary: Mapped[str] = mapped_column(Text, nullable=False, default="")
    severity: Mapped[str] = mapped_column(SHORT, nullable=False)
    score: Mapped[float | None] = mapped_column(Float)
    fix: Mapped[str | None] = mapped_column(SHORT)
    fix_engines: Mapped[str | None] = mapped_column(Text)
    references: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    first_seen_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    last_seen_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    fixed_at: Mapped[datetime | None] = mapped_column(DateTime)
    app: Mapped[App] = relationship(foreign_keys=[app_id])


class SecurityScan(Base):
    """An app's last scan: when, what it read, what went wrong."""

    __tablename__ = "security_scan"

    app_id: Mapped[str] = mapped_column(
        KEY, ForeignKey("app.id", ondelete="CASCADE"), primary_key=True
    )
    scanned_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    refs: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    lockfiles: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    toolchain: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    error: Mapped[str | None] = mapped_column(Text)
    app: Mapped[App] = relationship(foreign_keys=[app_id])


class AcceptedRisk(Base):
    """A vulnerability the project lives with, for one app or every app of it (`app_id` empty), until a date."""

    __tablename__ = "accepted_risk"
    __table_args__ = (Index("ix_accepted_risk_project_vuln", "project_id", "vuln_id"),)

    id: Mapped[str] = mapped_column(KEY, primary_key=True)
    project_id: Mapped[str] = mapped_column(
        KEY, ForeignKey("project.id", ondelete="CASCADE"), nullable=False
    )
    app_id: Mapped[str | None] = mapped_column(
        KEY, ForeignKey("app.id", ondelete="CASCADE")
    )
    vuln_id: Mapped[str] = mapped_column(SHORT, nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    until: Mapped[datetime | None] = mapped_column(DateTime)
    by: Mapped[str | None] = mapped_column(Text)
    by_user_id: Mapped[str | None] = mapped_column(KEY)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=now, server_default=func.now()
    )
    project: Mapped[Project] = relationship(foreign_keys=[project_id])
