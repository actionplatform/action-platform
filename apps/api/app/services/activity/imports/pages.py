"""What an app's imported releases and pull requests look like to a reader: pages and the full lists."""

from sqlalchemy.orm import Session as DbSession

from app.repositories.activity import PullRequestStore
from app.repositories.releases import ReadinessStore, ReleaseStore
from app.repositories.scopes import ScopeStore
from app.schemas import projects
from app.schemas.common import page_bounds


class ImportPages:
    def __init__(self, db: DbSession) -> None:
        self.releases = ReleaseStore(db)
        self.pulls = PullRequestStore(db)
        self.readiness = ReadinessStore(db)
        self.scopes = ScopeStore(db)

    def releases_page(self, app_id: str, page: int, per: int) -> projects.ReleasePage:
        page, per, offset = page_bounds(page, per)
        rows = self.releases.page(app_id, offset, per)
        scopes = {row.name for row in self.scopes.for_app(app_id)}
        readiness = {
            release_id: {stage: v for stage, v in verdicts.items() if stage in scopes}
            for release_id, verdicts in self.readiness.summary(
                [r.id for r in rows]
            ).items()
        }

        return projects.ReleasePage(
            items=[
                projects.ReleaseRow.model_validate(
                    {
                        **{
                            k: getattr(r, k)
                            for k in projects.ReleaseRow.model_fields
                            if k != "readiness"
                        },
                        "readiness": readiness.get(r.id, {}),
                    }
                )
                for r in rows
            ],
            total=self.releases.count(app_id),
            page=page,
            per=per,
        )

    def pull_requests_page(
        self, app_id: str, page: int, per: int
    ) -> projects.PullRequestPage:
        page, per, offset = page_bounds(page, per)

        return projects.PullRequestPage(
            items=[
                projects.PullRequestRow.model_validate(p, from_attributes=True)
                for p in self.pulls.page(app_id, offset, per)
            ],
            total=self.pulls.count(app_id),
            page=page,
            per=per,
        )

    def imports(self, app_id: str, errors: dict | None = None) -> projects.Imports:
        return projects.Imports(
            releases=[
                projects.ReleaseRow.model_validate(r, from_attributes=True)
                for r in self.releases.newest_first(app_id)
            ],
            pull_requests=[
                projects.PullRequestRow.model_validate(p, from_attributes=True)
                for p in self.pulls.newest_first(app_id)
            ],
            errors=errors or {},
        )
