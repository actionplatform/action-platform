"""Known vulnerabilities of a project's apps: one row per vulnerability, the per-app matrix, a queued scan."""

from __future__ import annotations

from datetime import date

from action_platform.remote.schemas.base import Open, UtcDateTime


class SecuritySummary(Open):
    critical: int = 0
    high: int = 0
    medium: int = 0
    low: int = 0
    total: int = 0
    in_production: int = 0
    fixable: int = 0
    median_days_to_fix: int | None = None


class SecurityFilters(Open):
    all: int = 0
    prod: int = 0
    fixable: int = 0
    fixed: int = 0


class SecurityRef(Open):
    kind: str
    name: str
    version: str | None = None


class FixPullRequest(Open):
    number: int
    url: str


class AcceptedRiskView(Open):
    reason: str
    until: date | None = None
    by: str | None = None


class VulnerableApp(Open):
    app_id: str
    name: str
    status: str = "open"
    release: str | None = None
    deploy_to: list[str] = []
    refs: list[SecurityRef] = []
    path: list[str] = []
    fix_pr: FixPullRequest | None = None


class Vulnerability(Open):
    id: str
    aliases: list[str] = []
    package: str
    ecosystem: str
    versions: list[str] = []
    severity: str
    cvss: float | None = None
    summary: str = ""
    direct: bool = False
    scope: str = "unknown"
    fixed_in: str | None = None
    in_production: bool = False
    first_seen: UtcDateTime
    accepted_risk: AcceptedRiskView | None = None
    status: str = "open"
    fixed_at: UtcDateTime | None = None
    apps: list[VulnerableApp] = []
    references: list[str] = []


class ProjectSecurity(Open):
    scanned_at: UtcDateTime | None = None
    scanning: bool = False
    summary: SecuritySummary
    filters: SecurityFilters
    items: list[Vulnerability] = []
    total: int = 0
    page: int = 1
    per_page: int = 25


class AppProduction(Open):
    scope: str
    version: str | None = None


class AppSecurity(Open):
    app_id: str
    name: str
    critical: int = 0
    high: int = 0
    medium: int = 0
    low: int = 0
    production: AppProduction | None = None
    scanned_at: UtcDateTime | None = None
    error: str | None = None


class AppSecurityList(Open):
    items: list[AppSecurity] = []


class SecurityScanQueued(Open):
    jobs: list[str] = []


class SecurityFixQueued(Open):
    job_id: str | None = None
    pull_request: FixPullRequest | None = None
