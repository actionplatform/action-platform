"""Release notes written by the organization's AI provider: the `release_notes` task on an existing tag, its answer written into the host release on apply, and the notes of a new release in the release flow."""

from __future__ import annotations

import json
import logging
from collections.abc import Callable
from typing import Any

from action_platform.abc.repo_view import RepoView
from action_platform.abc.source_host import DescribesChanges, ReadsRepository
from action_platform.core.ai import AIRunner
from action_platform.core.release import changelog
from action_platform.core.release.notes import (
    TAGGED,
    ReleaseInput,
    ReleaseNotes,
    ReleaseNotesTask,
    gather,
    markdown,
    previous_tag,
)
from action_platform.core.release.release import ReleasePlan
from action_platform.core.remote_view import HostView
from app.core.db.database import Database
from app.core.db.models import App, Organization
from app.core.errors import Gone, Invalid, NotFound
from app.core.shared.urls import GitUrl
from app.repositories.ai import AiResultStore, AiStore
from app.schemas import SourceCredentials
from app.services.access.caller import Caller
from app.services.access.job_dispatcher import JobDispatcher
from app.services.ai import (
    JOB_KIND,
    AiSource,
    AiTasks,
    ProviderFactory,
    TaskSpec,
    register_task,
)
from app.services.jobs import JobQueue
from app.services.workspace.host import host_reader

log = logging.getLogger("action_platform.ai")

TASK = ReleaseNotesTask.name


def _host(files: RepoView) -> tuple[ReadsRepository, str]:
    if isinstance(files, HostView) and isinstance(files.host, ReadsRepository):
        return files.host, files.repo

    raise Invalid(
        "release notes read the commits through the code host's API, which this app's host does not offer"
    )


def release_input(reader: ReadsRepository, repo: str, tag: str) -> ReleaseInput:
    """What the release `tag` holds: the commits since the tag before it, the pull requests and issues they name, and their conventional changelog."""
    match = TAGGED.match(tag)
    tags = [t.name for t in reader.tags(repo)]

    if match is None or tag not in tags:
        raise NotFound(f"no release tag {tag} on the remote")

    found = gather(reader, repo, tag, "", previous_tag(tags, tag), tag)
    found.changelog = changelog.render(
        match.group("version"), [r.title for r in found.by_kind("commit")]
    )

    return found


def source_of(source: AiSource) -> ReleaseInput:
    tag = str(source.params.get("tag") or "").strip()

    if not tag:
        raise Invalid("release_notes needs params.tag, the release to write notes for")

    reader, repo = _host(source.files)

    return release_input(reader, repo, tag)


SPEC = register_task(
    TaskSpec(
        name=TASK, permission="app.release", build=ReleaseNotesTask, source=source_of
    )
)


class ReleaseNotesService:
    def __init__(self, database: Database, sealer: Any, registry: Any) -> None:
        self.database = database
        self.sealer = sealer
        self.registry = registry

    def apply(
        self,
        organization: Organization,
        app: App,
        caller: Caller,
        tag: str,
        job_id: str,
        dry_run: bool = True,
    ) -> dict[str, Any]:
        """The body the notes a finished `release_notes` run proposed for `tag` give its host release, the conventional changelog kept below; written, and audited in the app's jobs, only when not `dry_run`."""
        queue = JobQueue(self.database)
        job = queue.get(job_id)
        payload = json.loads(job.payload or "{}") if job else {}

        if (
            job is None
            or job.kind != JOB_KIND
            or job.app_id != app.id
            or job.organization_id != organization.id
            or payload.get("task") != TASK
        ):
            raise NotFound("no release notes job on this app")

        if (payload.get("params") or {}).get("tag") != tag:
            raise Invalid(f"job {job_id} wrote the notes of another tag")

        if job.status != "done" or not job.result:
            raise Invalid(f"job {job_id} has no notes yet ({job.status})")

        proposed = ReleaseNotes.model_validate(json.loads(job.result)["value"])

        with AiTasks(self.database, self.sealer, self.registry).files(
            organization, app
        ) as files:
            reader, repo = _host(files)

            if not isinstance(reader, DescribesChanges):
                raise Invalid("this app's code host cannot replace a release body")

            found = release_input(reader, repo, tag)
            notes = ReleaseNotesTask().validate(proposed, found).value

            if notes.empty:
                raise Invalid("no bullet of these notes cites a change of the release")

            release = reader.release_of(repo, tag)

            if release is None:
                raise Gone(f"{tag} has no release on the code host to write notes into")

            body = changelog.presented(
                markdown(notes, found),
                changelog.entry_of(release.body or "") or found.changelog,
            )

            if not dry_run:
                reader.update_release(repo, tag, body)

        answer = {"tag": tag, "url": release.url, "body": body, "dry_run": dry_run}

        if dry_run:
            return answer

        JobDispatcher(queue).audit(
            organization,
            app,
            caller,
            "release_notes",
            f"projects/{app.project_id}/apps/{app.id}/releases/{tag}/notes",
            "POST",
            {"tag": tag, "job_id": job_id},
            {"tag": tag, "url": release.url},
        )

        return answer

    def describer(
        self,
        organization: Organization | None,
        app: App | None,
        credentials: SourceCredentials | None,
        url: str | None,
    ) -> Callable[[ReleasePlan], str | None] | None:
        """The notes of a new release for the release pull request and the host release, when the organization turned AI on; None leaves the release as it was. A failed, refused or empty answer gives None and the release goes on with its changelog."""
        if organization is None or app is None or not url:
            return None

        with self.database.session() as db:
            provider = ProviderFactory(AiStore(db, self.sealer)).for_organization(
                organization.id
            )

        repo = GitUrl(url).path
        reader = host_reader(credentials, repo) if repo else None

        if provider is None or reader is None or not repo:
            return None

        def describe(plan: ReleasePlan) -> str | None:
            try:
                with self.database.session() as db:
                    ProviderFactory(AiStore(db, self.sealer)).check_budget(
                        organization.id
                    )

                found = gather(
                    reader, repo, plan.tag, plan.changelog, plan.since, plan.base
                )
                outcome = AIRunner().run(ReleaseNotesTask(), found, provider)

                with self.database.session() as db:
                    AiResultStore(db).add(
                        organization.id, app.id, None, None, outcome.as_dict()
                    )
                    AiStore(db, self.sealer).add_usage(
                        organization.id,
                        outcome.usage.input_tokens,
                        outcome.usage.output_tokens,
                    )
            except Exception as e:
                log.warning(
                    "release notes for %s left to the changelog: %s", plan.tag, e
                )
                return None

            return None if outcome.value.empty else markdown(outcome.value, found)

        return describe
