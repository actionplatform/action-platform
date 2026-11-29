"""The management insights of the organization or one project: overview, delivery and risk over the last 7, 30 or 90 days."""

from __future__ import annotations

from typing import Annotated, Any, Literal

from pydantic import Field

from action_platform.mcp import schemas
from action_platform.mcp.annotations import READ_ONLY, tool
from action_platform.mcp.tools.remote.common import OrgId, org_of, project_of
from action_platform.remote.client import Remote


def register(mcp: Any, remote: Remote) -> None:
    @tool(mcp, annotations=READ_ONLY)
    def insights(
        section: Annotated[
            Literal["overview", "delivery", "risk"],
            Field(
                description="overview (KPIs with deltas, weekly prod deploys, needs attention, project scorecard), delivery (DORA metrics with tier and 12-week sparkline, lead time by stage, release cadence, CI health) or risk (prod vulnerabilities by severity, SLA, aging, critical and high table, governance)"
            ),
        ] = "overview",
        period: Annotated[
            Literal[7, 30, 90],
            Field(description="days, compared with the same number of days before"),
        ] = 30,
        project: Annotated[
            str | None,
            Field(
                description="project id or slug from list_projects; omitted, the whole organization"
            ),
        ] = None,
        page: Annotated[int, Field(ge=1)] = 1,
        per_page: Annotated[int, Field(ge=1, le=100)] = 25,
        organization: OrgId = None,
    ) -> schemas.Insights:
        """The management dashboard over the projects the caller sees (owner/admin: every project; members: their teams' projects), for the last `period` days against the `period` before. Durations are seconds, rates 0-1. The section's table is paginated: overview.projects, delivery.ci, risk.vulnerabilities. Package, version and advisory id are null for a viewer of the project; risk.by_team (governance per team) only for owner/admin. `collecting` names the figures read from pull request reviews (lead_time, stages, reviewed) that have no data yet, with `collecting_since`. No figure is per person."""
        if project is None:
            return remote.insights(section, period, None, page, per_page, organization)

        row = project_of(remote, project, organization)

        return remote.insights(section, period, row.id, page, per_page, org_of(row))
