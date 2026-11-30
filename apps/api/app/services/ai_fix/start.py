"""Starting a Fix with AI run: the checks a request passes and the brief the run is queued with."""

from __future__ import annotations

from typing import Any

from app.core.db import DbSession
from app.core.db.models import AiFixRun, App, Project
from app.core.errors import Conflict, Unprocessable
from app.schemas.ai_fix import AiFixRequest
from app.schemas.refs import OrganizationRef
from app.services.ai_fix.runs import (
    check_available,
    fix_pull_request,
    pull_request_brief,
    queue_ai_fix,
    refuse_relock,
    run_of,
    sandbox_of,
)
from app.services.ci import Pipelines
from app.services.ci.prompt import CiFixPrompt
from app.services.security import FixPrompt


class Starter:
    database: Any
    sealer: Any
    queue: Any

    def start(
        self,
        db: DbSession,
        pipelines: Pipelines,
        organization: OrganizationRef,
        project: Project,
        app: App,
        body: AiFixRequest,
        user_id: str,
    ) -> AiFixRun:
        """An `ai_fix` run on the organization's model; a second start of the same target answers the run that has not ended."""
        mode = check_available(db, self.sealer, organization.id, self.database)
        ref = ""
        pr = None

        if body.pull_request is not None:
            if body.kind != "security_fix_ai":
                raise Unprocessable("only a security fix runs on a pull request")

            if mode != "ci":
                raise Conflict(
                    "Fix with AI on an existing pull request commits through the code host's API, which is CI mode: in sandbox mode it opens its own pull request (Settings › AI picks the mode)"
                )

            pr = fix_pull_request(db, app, body.pull_request)
        elif mode == "ci" and body.kind == "security_fix_ai":
            refuse_relock(db, app, sandbox_of(self.database).ready)

        if body.kind == "ci_fix_ai":
            if body.run is None:
                raise Unprocessable("a CI fix names the failed run")

            brief = CiFixPrompt(pipelines).build(
                organization.id, app, body.job, body.run
            )
            ref = (
                pipelines.run(organization.id, app, body.job, body.run).run.branch or ""
            )
        else:
            brief = FixPrompt(db).build(project, [app], app_id=app.id)

            if pr is not None:
                brief = pull_request_brief(brief, pr)

        job_id = queue_ai_fix(
            self.queue,
            db,
            organization.id,
            app,
            body.kind,
            brief,
            user_id=user_id,
            run=body.run,
            ci_job=body.job,
            ref=ref,
            mode=mode,
            pull_request=body.pull_request,
        )

        return run_of(db, app.id, job_id)
