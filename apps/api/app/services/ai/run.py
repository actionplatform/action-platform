"""The `ai_task` job: one registered task on one app, its answer reused when the same input was already answered by the same model and prompt."""

from __future__ import annotations

import logging
from collections.abc import Callable
from contextlib import AbstractContextManager
from typing import Any

from action_platform.abc.repo_view import RepoView
from action_platform.core.ai import AIRunner
from app.core.db.database import Database
from app.core.db.models import App, Organization
from app.core.errors import Forbidden, NotFound
from app.repositories.ai import AiResultStore, AiStore
from app.schemas import SourceCredentials
from app.services.ai.factory import ProviderFactory
from app.services.ai.tasks import AiSource, task_spec
from app.services.integrations.hosts.directory import IntegrationsDirectory
from app.services.workspace.views import ReleaseFiles

log = logging.getLogger("action_platform.ai")

JOB_KIND = "ai_task"
OFF = "AI is off for this organization: an admin turns it on in Settings, AI"

Files = Callable[[Organization, App], AbstractContextManager[RepoView]]


def payload_of(
    organization_id: str,
    app: App,
    task: str,
    params: dict[str, Any],
    user_id: str,
) -> dict[str, Any]:
    return {
        "path": f"projects/{app.project_id}/apps/{app.id}/ai/{task}",
        "method": "POST",
        "body": params,
        "registry_id": app.registry_id,
        "organization_id": organization_id,
        "app_id": app.id,
        "user_id": user_id,
        "task": task,
        "params": params,
    }


class AiTasks:
    def __init__(
        self,
        database: Database,
        sealer: Any,
        registry: Any,
        factory: Callable[[AiStore], ProviderFactory] = ProviderFactory,
        files: Files | None = None,
    ) -> None:
        self.database = database
        self.sealer = sealer
        self.registry = registry
        self.factory = factory
        self.files = files or self._head

    def available(self, organization_id: str) -> bool:
        with self.database.session() as db:
            return (
                self.factory(AiStore(db, self.sealer)).for_organization(organization_id)
                is not None
            )

    def run(self, payload: dict[str, Any]) -> dict[str, Any]:
        spec = task_spec(payload["task"])
        params = dict(payload.get("params") or {})

        with self.database.session() as db:
            organization = db.get(Organization, payload["organization_id"])
            app = db.get(App, payload["app_id"])

            if organization is None or app is None:
                raise NotFound("the app is gone")

            factory = self.factory(AiStore(db, self.sealer))
            provider = factory.for_organization(organization.id)

            if provider is None:
                raise Forbidden(OFF)

            factory.check_budget(organization.id)

        task = spec.build()
        runner = AIRunner()
        log.info(
            "%s on %s with %s/%s", task.name, app.name, provider.name, provider.model
        )

        with self.files(organization, app) as files:
            source = spec.source(AiSource(organization, app, params, files))
            prepared = runner.prepare(task, source)
            log.info(
                "%d input(s) read, %d left out",
                len([i for i in prepared.inputs if i.kind != "notice"]),
                len(prepared.skipped),
            )

            with self.database.session() as db:
                found = AiResultStore(db).reusable(
                    organization.id,
                    task.name,
                    prepared.digest,
                    task.prompt_version,
                    provider.model,
                )

                if found is not None:
                    log.info("the same input was answered before: reused, no new call")

                    return {
                        **AiResultStore.outcome_of(found),
                        "reused": True,
                        "result_id": found.id,
                    }

            outcome = runner.run(task, source, provider, prepared).as_dict()

        with self.database.session() as db:
            row = AiResultStore(db).add(
                organization.id,
                app.id,
                payload.get("job_id"),
                payload.get("user_id"),
                outcome,
            )
            AiStore(db, self.sealer).add_usage(
                organization.id,
                outcome["usage"]["input_tokens"],
                outcome["usage"]["output_tokens"],
            )
            result_id = row.id

        log.info("%d part(s) dropped by the platform's check", len(outcome["dropped"]))

        return {**outcome, "reused": False, "result_id": result_id}

    def _head(
        self, organization: Organization, app: App
    ) -> AbstractContextManager[RepoView]:
        with self.database.session() as db:
            directory = IntegrationsDirectory(db, self.sealer)
            found = directory.credentials_for(
                organization.id, directory.app_host_id(organization.id, app)
            )

        credentials = SourceCredentials(**found.as_dict()) if found else None

        return ReleaseFiles(self.registry, credentials).at_head(app.registry_id)
