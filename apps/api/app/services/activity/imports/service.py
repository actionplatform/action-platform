"""Releases and pull requests of an app, imported from its code host into the `release` and `pull_request` tables; the clone's tags land in `release` too, so every tag has a row."""

import uuid
from dataclasses import asdict
from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session as DbSession

from action_platform.abc.source_host import (
    ListsPullRequests,
    PublishesReleases,
    ReviewsPullRequests,
    SourceHost,
)
from action_platform.core.context import PullRequestRow, ReleaseRow
from action_platform.core.exception import ConfigError, ProviderError
from action_platform.core.rest import RateLimited
from action_platform.providers.source import build_source_host
from app.core.db.models import PullRequest
from app.core.shared.clock import now
from app.core.shared.credentials import Credentials
from app.repositories.releases.store import ReleaseStore

REVIEWS_PER_SYNC = 30
REVIEW_HISTORY = timedelta(days=90)


class ActivityService:
    """Releases and pull requests copied from the source host into the database, so pages and agents read them without touching the provider."""

    def __init__(self, db: DbSession) -> None:
        self.db = db

    @staticmethod
    def source_for(creds: Credentials, repo: str) -> SourceHost | None:
        """The library's provider for the host, carrying the request's token — the same class the CLI releases and opens pull requests with."""
        try:
            return build_source_host(
                creds.kind,
                repo,
                base_url=creds.base_url,
                token=creds.token,
                username=creds.username,
            )
        except ConfigError:
            return None

    def remote_releases(self, creds: Credentials, repo: str) -> list[ReleaseRow]:
        source = self.source_for(creds, repo)

        if not isinstance(source, PublishesReleases):
            return []

        return source.releases(repo)

    def remote_pull_requests(
        self, creds: Credentials, repo: str, since: datetime | None = None
    ) -> list[PullRequestRow]:
        source = self.source_for(creds, repo)

        if not isinstance(source, ListsPullRequests):
            return []

        return source.pull_requests(repo, since=since)

    def sync_releases(
        self, app_id: str, creds: Credentials | None, repo: str | None
    ) -> int:
        if creds is None or not repo:
            raise ProviderError("no source host")

        remote = self.remote_releases(creds, repo)
        store = ReleaseStore(self.db)

        for item in remote:
            store.ensure(
                app_id,
                item.tag,
                item.source,
                sha=item.sha,
                name=item.name,
                body=item.body,
                url=item.url,
                author=item.author,
                prerelease=item.prerelease,
                draft=item.draft,
                published_at=item.published_at,
            )

        return len(remote)

    def sync_tags(self, app_id: str, tags: list[dict[str, Any]]) -> int:
        """Every tag of the clone as a release row — what no host names still exists."""
        return ReleaseStore(self.db).from_tags(app_id, tags)

    def sync_pull_requests(
        self, app_id: str, creds: Credentials | None, repo: str | None
    ) -> int:
        if creds is None or not repo:
            raise ProviderError("no source host")

        since = self.db.scalar(
            select(func.max(PullRequest.updated_at)).where(PullRequest.app_id == app_id)
        )
        remote = self.remote_pull_requests(creds, repo, since)
        by_number = {
            r.number: r
            for r in self.db.scalars(
                select(PullRequest).where(PullRequest.app_id == app_id)
            )
        }

        for item in remote:
            row = by_number.get(item.number)

            if row is None:
                row = PullRequest(id=str(uuid.uuid4()), app_id=app_id)
                self.db.add(row)

            for key, value in asdict(item).items():
                setattr(row, key, value)

        self.db.flush()
        self.sync_reviews(app_id, creds, repo)

        return len(remote)

    def sync_reviews(self, app_id: str, creds: Credentials, repo: str) -> int:
        """The first commit, first review and approval of the pull requests not read yet or changed since, the latest updated first, up to `REVIEWS_PER_SYNC` per sync; merged ones go back `REVIEW_HISTORY`."""
        source = self.source_for(creds, repo)

        if not isinstance(source, ReviewsPullRequests):
            return 0

        moment = now()
        rows = self.db.scalars(
            select(PullRequest)
            .where(
                PullRequest.app_id == app_id,
                PullRequest.state != "closed",
                or_(
                    PullRequest.reviewed_at.is_(None),
                    PullRequest.updated_at > PullRequest.reviewed_at,
                ),
                or_(
                    PullRequest.state == "open",
                    PullRequest.merged_at >= moment - REVIEW_HISTORY,
                ),
            )
            .order_by(PullRequest.updated_at.desc())
            .limit(REVIEWS_PER_SYNC)
        ).all()
        done = 0

        for row in rows:
            try:
                review = source.pull_request_review(repo, row.number, row.author)
            except RateLimited:
                break
            except ProviderError:
                continue

            row.first_commit_at = review.first_commit_at
            row.first_review_at = review.first_review_at
            row.approved = review.approved
            row.reviewed_at = moment
            done += 1

        self.db.flush()

        return done

    def sync_all(
        self,
        app_id: str,
        creds: Credentials | None,
        repo: str | None,
        tags: list[dict[str, Any]] | None = None,
    ) -> dict[str, str | None]:
        errors: dict[str, str | None] = {}

        if tags is not None:
            self.sync_tags(app_id, tags)

        for name, fn in (
            ("releases", self.sync_releases),
            ("pull_requests", self.sync_pull_requests),
        ):
            try:
                fn(app_id, creds, repo)
                errors[name] = None
            except ProviderError as e:
                errors[name] = str(e)

        return errors
