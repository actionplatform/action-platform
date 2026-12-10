"""The delivery metrics of the organization or one project, and the runtime metrics of an app in one scope."""

from __future__ import annotations

from typing import Annotated, Any, Literal

from pydantic import Field

from action_platform.core.observe import MAX_SINCE_MINUTES, METRICS
from action_platform.core.operations import operation
from action_platform.core.periods import days
from action_platform.mcp import schemas
from action_platform.mcp.annotations import READ_ONLY, legacy_tool, tool
from action_platform.mcp.tools.remote.common import (
    AppId,
    OrgId,
    app_in_project,
    org_of,
    organization_for,
    project_of,
)
from action_platform.remote.client import Remote

SECTION = Annotated[
    Literal["overview", "delivery", "risk"],
    Field(
        description="overview (KPIs with deltas, weekly prod deploys, needs attention, project scorecard), delivery (DORA metrics with tier and 12-week sparkline, lead time by stage, release cadence, CI health) or risk (prod vulnerabilities by severity, SLA, aging, critical and high table, governance)"
    ),
]
PROJECT = Annotated[
    str | None,
    Field(
        description="project id or slug from projects_list; omitted, the whole organization"
    ),
]
PAGE = Annotated[int, Field(ge=1)]
PER_PAGE = Annotated[int, Field(ge=1, le=100)]


def read(
    remote: Remote,
    section: str,
    period: int,
    project: str | None,
    page: int,
    per_page: int,
    organization: str | None,
) -> schemas.Insights:
    """One section of the dashboard for `period` days, of the organization or of one project."""
    if project is None:
        return remote.insights(
            section,
            period,
            None,
            page,
            per_page,
            organization_for(remote, organization),
        )

    row = project_of(remote, project, organization)

    return remote.insights(section, period, row.id, page, per_page, org_of(row))


def register(mcp: Any, remote: Remote) -> None:
    @tool(mcp, operation("metrics", "query"), annotations=READ_ONLY)
    def metrics_query(
        id: AppId,
        scope: Annotated[
            str, Field(description="A scope name from scopes_list: dev, prod")
        ],
        metric: Annotated[
            Literal["cpu", "memory", "requests", "errors", "latency"],
            Field(description=f"One of: {', '.join(METRICS)}"),
        ],
        since: Annotated[
            int,
            Field(
                ge=1,
                le=MAX_SINCE_MINUTES,
                description="minutes back; the platform caps it at a day",
            ),
        ] = 60,
    ) -> schemas.MetricsView:
        """The app's `metric` in `scope` over the last `since` minutes, one series per target: name, unit and points (timestamp in epoch ms, value), oldest first. `available` is false, with `detail`, when nothing reads this app's metrics."""
        project, app = app_in_project(remote, id)

        return remote.metrics(project.id, app.id, scope, metric, since, org_of(project))

    @tool(
        mcp,
        operation("metrics", "delivery"),
        aliases=(),
        annotations=READ_ONLY,
    )
    def metrics_delivery(
        section: SECTION = "delivery",
        since: Annotated[
            Literal["7d", "30d", "90d"],
            Field(description="window, compared with the same span before"),
        ] = "30d",
        project: PROJECT = None,
        page: Annotated[PAGE, Field(description="Page of the section's table")] = 1,
        per_page: Annotated[
            PER_PAGE, Field(description="Rows per page, up to 100")
        ] = 25,
        organization: OrgId = None,
    ) -> schemas.Insights:
        """The management dashboard over the projects the caller sees (owner/admin: every project; members: their teams' projects), for the last the last `since` against the same span before. Durations are seconds, rates 0-1. The section's table is paginated: overview.projects, delivery.ci, risk.vulnerabilities. Package, version and advisory id are null for a viewer of the project; risk.by_team (governance per team) only for owner/admin. `collecting` names the figures read from pull request reviews (lead_time, stages, reviewed) that have no data yet, with `collecting_since`. No figure is per person."""
        return read(remote, section, days(since), project, page, per_page, organization)

    @legacy_tool(mcp, "insights", "metrics_delivery", annotations=READ_ONLY)
    def insights(
        section: SECTION = "overview",
        period: Annotated[
            Literal[7, 30, 90],
            Field(description="days, compared with the same number of days before"),
        ] = 30,
        project: PROJECT = None,
        page: PAGE = 1,
        per_page: PER_PAGE = 25,
        organization: OrgId = None,
    ) -> schemas.Insights:
        """The management dashboard over the projects the caller sees (owner/admin: every project; members: their teams' projects), for the last the last `period` days against the same span before. Durations are seconds, rates 0-1. The section's table is paginated: overview.projects, delivery.ci, risk.vulnerabilities. Package, version and advisory id are null for a viewer of the project; risk.by_team (governance per team) only for owner/admin. `collecting` names the figures read from pull request reviews (lead_time, stages, reviewed) that have no data yet, with `collecting_since`. No figure is per person."""
        return read(remote, section, period, project, page, per_page, organization)
