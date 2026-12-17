"""Releases and pull requests of an app, imported from its code host into the `release` and `pull_request` tables; the clone's tags land in `release` too, so every tag has a row."""

from datetime import datetime, timedelta
from typing import Any

from action_platform.abc.source_host import (
    ListsPullRequests,
    PublishesReleases,
    ReviewsPullRequests,
    SourceHost,
)
from action_platform.core.context import PullRequestReview, PullRequestRow, ReleaseRow
from action_platform.core.exception import ConfigError, ProviderError
from action_platform.core.rest import RateLimited
from action_platform.providers.source import build_source_host
from app.core.db.database import Sessions
from app.core.shared.clock import now
from app.core.shared.credentials import Credentials
from app.repositories.activity import PullRequestStore
from app.repositories.releases.store import ReleaseStore

REVIEWS_PER_SYNC = 30
REVIEW_HISTORY = timedelta(days=90)


class ActivityService:
    """Releases and pull requests copied from the source host into the database, so pages and agents read them without touching the provider. Each step takes its own session from `sessions`, and no session is open while the host answers."""

    def __init__(self, sessions: Sessions) -> None:
        self.sessions = sessions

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

        with self.sessions() as db:
            store = ReleaseStore(db)

            for item in sorted(remote, key=lambda item: item.tag):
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
        with self.sessions() as db:
            return ReleaseStore(db).from_tags(app_id, tags)

    def sync_pull_requests(
        self, app_id: str, creds: Credentials | None, repo: str | None
    ) -> int:
        if creds is None or not repo:
            raise ProviderError("no source host")

        with self.sessions() as db:
            since = PullRequestStore(db).latest_update(app_id)

        remote = self.remote_pull_requests(creds, repo, since)

        with self.sessions() as db:
            PullRequestStore(db).upsert(app_id, remote)

        self.sync_reviews(app_id, creds, repo)

        return len(remote)

    def sync_reviews(self, app_id: str, creds: Credentials, repo: str) -> int:
        """The first commit, first review and approval of the pull requests not read yet or changed since, the latest updated first, up to `REVIEWS_PER_SYNC` per sync; merged ones go back `REVIEW_HISTORY`."""
        source = self.source_for(creds, repo)

        if not isinstance(source, ReviewsPullRequests):
            return 0

        moment = now()

        with self.sessions() as db:
            pending = PullRequestStore(db).unreviewed(
                app_id, moment - REVIEW_HISTORY, REVIEWS_PER_SYNC
            )

        reviews: dict[str, PullRequestReview] = {}

        for row in pending:
            try:
                reviews[row.id] = source.pull_request_review(
                    repo, row.number, row.author
                )
            except RateLimited:
                break
            except ProviderError:
                continue

        with self.sessions() as db:
            PullRequestStore(db).reviewed(reviews, moment)

        return len(reviews)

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
