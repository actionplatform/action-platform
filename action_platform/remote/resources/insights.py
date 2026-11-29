"""The management insights: overview, delivery or risk over the projects the caller sees."""

from __future__ import annotations

from action_platform.remote.resources.base import Resource, _as
from action_platform.remote.schemas import Insights


class InsightsAPI(Resource):
    def insights(
        self,
        section: str = "overview",
        period: int = 30,
        project: str | None = None,
        page: int = 1,
        per_page: int = 25,
        organization: str | None = None,
    ) -> Insights:
        return _as(
            Insights,
            self._call(
                "GET",
                "insights",
                None,
                organization,
                scope="project" if project else "org",
                id=project,
                period=str(period),
                section=section,
                page=str(page),
                per_page=str(per_page),
            ),
        )
