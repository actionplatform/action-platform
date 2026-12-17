"""An app's pipelines read live from its CI: the jobs it names, their runs, and one run's stages, log, tests and artifacts — passed through to the member, never stored."""

from __future__ import annotations

from collections.abc import Callable, Iterable, Iterator
from dataclasses import asdict, replace
from datetime import datetime, timedelta, timezone
from typing import TypeVar

from action_platform.abc.ci_runner import Check, CIRunner, LogChunk
from action_platform.core.context import Run
from action_platform.core.exception import ActionPlatformError
from action_platform.core.flow.waiting import describe
from action_platform.core.security.redact import redact, strip_console_notes
from action_platform.core.targets import EMBEDDED_EXECUTORS, TargetSpec
from app.core.db.models import App, RegistryEntry
from app.core.errors import Forbidden, Invalid, NotFound, Upstream
from app.schemas import ci as schemas
from app.schemas.common import page_bounds
from app.services.ci.service import CiService
from app.services.ci.trigger import clean_trigger
from app.services.workspace.app_context import AppContext

MAX_LOG_BYTES = 256 * 1024
DEFAULT_LOG_BYTES = 64 * 1024
DOWNLOAD_WINDOW = 1024 * 1024
MAX_PENDING_LINE = 64 * 1024
RUNS_PER_JOB = 25
MAX_RUNS = 100
MAX_FAILURES = 200
MAX_STACK = 16 * 1024
LIVE = ("queued", "running")
HOLDING = (*LIVE, "failure")
EPOCH = datetime.min.replace(tzinfo=timezone.utc)
SLACK = timedelta(minutes=2)

T = TypeVar("T")


def supports(runner: CIRunner, method: str) -> bool:
    """Whether the runner answers `method` at all, without calling the CI."""
    own = getattr(type(runner), method, None)

    return callable(own) and own is not getattr(CIRunner, method, None)


def _elapsed_ms(check: Check, now: datetime) -> int | None:
    if check.status not in LIVE or check.started_at is None:
        return None

    return max(0, int((now - check.started_at).total_seconds() * 1000))


def text_of(piece: str | bytes) -> str:
    return piece.decode("utf-8", "replace") if isinstance(piece, bytes) else piece


def optional(read: Callable[[], T]) -> T | None:
    """What the CI answered, or None when it cannot answer or fails: the page shows the rest."""
    try:
        return read()
    except (NotImplementedError, ActionPlatformError):
        return None


def upstream(read: Callable[[], T]) -> T:
    try:
        return read()
    except NotImplementedError as e:
        raise NotFound(str(e)) from e
    except ActionPlatformError as e:
        raise Upstream(str(e)) from e


def read_log(
    runner: CIRunner,
    job: str,
    number: int,
    start: int,
    node: str | None,
    limit: int,
) -> LogChunk:
    return runner.log(job, number, start, node, limit)


def masked_lines(chunks: Iterable[str]) -> Iterator[bytes]:
    """Chunks re-cut on line ends, so a secret split across two reads is still masked; a line longer than the bound is let through as it is."""
    pending = ""

    for text in chunks:
        pending += text
        cut = pending.rfind("\n")

        if cut == -1 and len(pending) < MAX_PENDING_LINE:
            continue

        head, pending = (
            (pending[: cut + 1], pending[cut + 1 :]) if cut != -1 else (pending, "")
        )
        yield redact(strip_console_notes(head)).encode("utf-8")

    if pending:
        yield redact(strip_console_notes(pending)).encode("utf-8")


def capped(text: str, limit: int = MAX_LOG_BYTES) -> tuple[str, bool]:
    """At most `limit` bytes of `text`, its end kept: the newest lines are the ones a member follows."""
    data = text.encode("utf-8")

    if len(data) <= limit:
        return text, False

    tail = data[-limit:].decode("utf-8", "ignore")
    newline = tail.find("\n")

    if 0 <= newline < 4096:
        tail = tail[newline + 1 :]

    skipped = len(data) - len(tail.encode("utf-8"))

    return f"[{skipped} bytes skipped: download the log to read them]\n{tail}", True


def run_ref(run: Run, spec: TargetSpec | None) -> str | None:
    """The ref a run shows: the tag its target's `version_parameter` names, else the ref the CI reports."""
    if spec is not None and spec.version_parameter:
        value = (run.params.get(spec.version_parameter) or "").strip()

        if value and spec.run_version(None, run.params) is not None:
            tag = value.removeprefix("refs/")

            return tag if tag.startswith("tags/") else f"tags/{tag}"

    return run.branch


def cause_lines(run: Run) -> list[str]:
    lines = []

    for cause in run.causes:
        text = clean_trigger(cause.description)

        if text:
            lines.append(
                f"{text} ({cause.user})"
                if cause.user and cause.user not in text
                else text
            )

    return lines


def run_row(
    job: str, run: Run, spec: TargetSpec | None = None
) -> schemas.CiPipelineRun:
    return schemas.CiPipelineRun(
        job=job,
        number=run.number,
        status=run.status,
        name=run.name,
        url=run.url,
        branch=run_ref(run, spec),
        sha=run.sha,
        trigger=clean_trigger(run.trigger),
        started_at=run.started_at,
        duration_ms=run.duration_ms,
    )


def utc(value: datetime) -> datetime:
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value


def started(row: schemas.CiPipelineRun) -> datetime:
    return EPOCH if row.started_at is None else utc(row.started_at)


class Pipelines:
    def __init__(self, ci: CiService, context: AppContext) -> None:
        self.ci = ci
        self.context = context

    def release(self) -> None:
        self.ci.db.commit()

    def targets_of(self, app: App) -> list[TargetSpec]:
        """The app's deploy targets, read with the request's connection back in the pool, since the store opens a session of its own."""
        self.release()

        try:
            return list(self.context.config_of(app).targets)
        except ActionPlatformError:
            return []

    def runner(self, organization_id: str, app: App) -> CIRunner:
        self.release()
        repo = self.context.repo_of(app)

        try:
            runner = self.ci.runner_for(organization_id, app, repo)
        except ActionPlatformError as e:
            raise Upstream(str(e)) from e

        self.release()

        return runner

    def jobs(
        self, organization_id: str, app: App, kind: str | None = None
    ) -> list[schemas.CiJob]:
        """The app's CI job, then every job or workflow its deploy targets run on the same CI."""
        kind = kind or self.ci.kind_of(organization_id, app)

        if kind == "none":
            return []

        found: dict[str, schemas.CiJob] = {}

        if app.ci_job or kind in EMBEDDED_EXECUTORS:
            found[app.ci_job or ""] = schemas.CiJob(
                name=app.ci_job or "", kind="ci", label="CI"
            )

        targets = self.targets_of(app)

        for spec in targets:
            name = spec.job or spec.workflow

            if spec.run_by != kind or not name:
                continue

            label = spec.name + (f" · {', '.join(spec.stages)}" if spec.stages else "")
            known = found.get(name)

            if known is None:
                found[name] = schemas.CiJob(name=name, kind="cd", label=label)
            elif known.kind == "cd":
                known.label = f"{known.label}, {label}"

        return list(found.values())

    def spec_of(self, app: App, job: str) -> TargetSpec | None:
        return next(
            (
                t
                for t in self.targets_of(app)
                if job in (t.job, t.workflow) and t.version_parameter
            ),
            None,
        )

    def job_of(self, organization_id: str, app: App, job: str) -> schemas.CiJob:
        """The app's pipeline `job` names: its full path, the last part of one path alone, or the only pipeline when `job` is empty."""
        jobs = self.jobs(organization_id, app)
        exact = next((j for j in jobs if j.name == job), None)

        if exact is not None:
            return exact

        found = (
            jobs
            if not job
            else [j for j in jobs if j.name.rsplit("/", 1)[-1] == job.strip("/")]
        )

        if len(found) == 1:
            return found[0]

        names = ", ".join(j.name for j in jobs if j.name) or "none"

        if found:
            raise Invalid(
                f"{job or 'an empty job'} matches several pipelines: name one of {names}"
            )

        raise NotFound(
            f"{job or 'the CI job'} is not a pipeline of this app; its pipelines: {names}"
        )

    def runs(
        self,
        organization_id: str,
        app: App,
        job: str | None = None,
        status: str | None = None,
        limit: int = 50,
        page: int | None = None,
        per: int = 10,
    ) -> schemas.CiPipelines:
        kind = self.ci.kind_of(organization_id, app)
        jobs = self.jobs(organization_id, app, kind)

        if not jobs:
            return schemas.CiPipelines(kind=kind, jobs=[], runs=[])

        chosen = jobs if job is None else [self.job_of(organization_id, app, job)]
        runner = self.runner(organization_id, app)
        rows: list[schemas.CiPipelineRun] = []
        errors: list[schemas.CiJobError] = []

        for item in chosen:
            try:
                found = runner.runs(item.name, RUNS_PER_JOB)
            except (NotImplementedError, ActionPlatformError) as e:
                errors.append(schemas.CiJobError(job=item.name, error=str(e)))
                continue

            spec = self.spec_of(app, item.name)
            rows.extend(run_row(item.name, r, spec) for r in found)

        if status:
            rows = [r for r in rows if r.status == status]

        rows.sort(key=lambda r: (started(r), r.number), reverse=True)

        if page is None:
            shown = rows[: max(1, min(limit, MAX_RUNS))]
            page, per = 1, len(shown)
        else:
            page, per, offset = page_bounds(page, per)
            shown = rows[offset : offset + per]

        return schemas.CiPipelines(
            kind=kind,
            jobs=jobs,
            runs=shown,
            errors=errors,
            total=len(rows),
            page=page,
            per=per,
        )

    def deploy_runs(
        self,
        organization_id: str,
        app: App,
        stage: str | None,
        version: str,
        since: datetime | None = None,
        until: datetime | None = None,
        urls: list[str] | None = None,
    ) -> schemas.CiDeployRuns:
        """The run each CI-run target of `stage` made for one deploy of `version`: the run a result links to, else the one that shipped that version within the deploy's time."""
        kind = self.ci.kind_of(organization_id, app)
        version = version.lstrip("v")
        links = set(urls or [])

        targets = self.targets_of(app)

        specs = [
            s
            for s in targets
            if s.run_by == kind
            and not s.platform
            and (s.job or s.workflow)
            and (not stage or s.serves(stage))
        ]

        if kind == "none" or not specs:
            return schemas.CiDeployRuns(runs=[])

        runner = self.runner(organization_id, app)
        low = utc(since) - SLACK if since else None
        high = utc(until) + SLACK if until else None
        found: list[schemas.CiDeployRun] = []

        for spec in specs:
            job = spec.job or spec.workflow

            try:
                runs = runner.runs(job, RUNS_PER_JOB)
            except (NotImplementedError, ActionPlatformError):
                continue

            def ships(run: Run, spec=spec) -> bool:
                if spec.run_version(run.branch, run.params) != version:
                    return False

                ran = spec.run_stage(run.params)

                if stage and ran and ran != stage:
                    return False

                at = utc(run.started_at) if run.started_at else None

                return at is None or (
                    (low is None or at >= low) and (high is None or at <= high)
                )

            match = next((r for r in runs if r.url and r.url in links), None)

            if match is None:
                candidates = sorted(
                    (r for r in runs if ships(r)),
                    key=lambda r: utc(r.started_at) if r.started_at else EPOCH,
                )
                match = candidates[0] if candidates else None

            if match is not None:
                found.append(
                    schemas.CiDeployRun(target=spec.name, run=run_row(job, match, spec))
                )

        return schemas.CiDeployRuns(runs=found)

    def run(
        self, organization_id: str, app: App, job: str, number: int
    ) -> schemas.CiRunDetail:
        item = self.job_of(organization_id, app, job)
        job = item.name
        runner = self.runner(organization_id, app)
        run = upstream(lambda: runner.run(job, number))
        stages = optional(lambda: runner.stages(job, number))
        inputs = (
            optional(lambda: runner.pending_inputs(job, number))
            if run.status in LIVE
            else None
        )

        return schemas.CiRunDetail(
            run=run_row(job, run, self.spec_of(app, job)),
            job=item,
            parameters={k: redact(str(v)) for k, v in (run.params or {}).items()},
            causes=cause_lines(run),
            changes=[
                schemas.CiChange(sha=c.sha, author=c.author, message=c.message)
                for c in run.changes
            ],
            stages=None
            if stages is None
            else [
                schemas.CiStage(
                    id=s.id,
                    name=s.name,
                    status=s.status,
                    started_at=s.started_at,
                    duration_ms=s.duration_ms,
                    parent_id=s.parent_id,
                )
                for s in stages
            ],
            pending_inputs=None
            if inputs is None
            else [schemas.CiPendingInput(id=i.id, message=i.message) for i in inputs],
            waiting=self.waiting(runner, job) if run.status == "queued" else None,
            supports=schemas.CiSupports(
                log=supports(runner, "log"),
                tests=supports(runner, "tests"),
                artifacts=supports(runner, "artifacts"),
            ),
        )

    def cancel(
        self, organization_id: str, app: App, job: str, number: int
    ) -> schemas.CiRunAction:
        """Ask the app's CI to stop run `number`."""
        runner = self.runner(organization_id, app)
        upstream(lambda: runner.cancel(job, number))

        return schemas.CiRunAction(number=number, job=job, action="cancel")

    def retry(
        self,
        organization_id: str,
        app: App,
        job: str,
        number: int,
        releases: bool = False,
    ) -> schemas.CiRunAction:
        """Run `number` again; a caller who cannot release (`releases` false) is held to the rules that govern starting a run on the branch it ran on."""
        runner = self.runner(organization_id, app)

        if not releases:
            branch = upstream(lambda: runner.run(job, number)).branch

            if not branch:
                raise Forbidden(
                    "retrying a run whose branch is unknown needs app.release"
                )

            if why := self.ci.refusal(organization_id, app, branch):
                raise Forbidden(why)

        retried = upstream(lambda: runner.retry(job, number))

        return schemas.CiRunAction(
            number=number, job=job, action="retry", url=retried.url
        )

    def waiting(self, runner: CIRunner, job: str) -> str | None:
        queue = optional(runner.queue) or []

        return next((q.why for q in queue if q.job == job and q.why), None)

    def checks(
        self, organization_id: str, app: App, ref: str | None = None
    ) -> schemas.CiChecks:
        entry = self.ci.db.get(RegistryEntry, app.registry_id)
        ref = (ref or "").strip() or (entry.default_branch if entry else "")

        if not ref:
            raise Invalid("name a branch, a commit sha or a pull request number")

        runner = self.runner(organization_id, app)

        found = upstream(lambda: runner.checks(ref))
        now = datetime.now(timezone.utc)
        rows = [
            schemas.CiCheck(**asdict(c), elapsed_ms=_elapsed_ms(c, now)) for c in found
        ]

        return schemas.CiChecks(
            kind=runner.name,
            ref=ref,
            checks=rows,
            problems=[
                describe(c.name, c.status, c.started_at, now)
                for c in found
                if c.status in HOLDING
            ],
        )

    def log(
        self,
        organization_id: str,
        app: App,
        job: str,
        number: int,
        start: int = 0,
        node: str | None = None,
        tail: bool = False,
        before: int | None = None,
        limit: int | None = None,
    ) -> schemas.CiLogChunk:
        if start < 0:
            raise Invalid("start is an offset: 0 or more")

        if before is not None and before < 0:
            raise Invalid("before is an offset: 0 or more")

        if tail and before is not None:
            raise Invalid("read the tail or the window before an offset, not both")

        if limit is not None and not 1 <= limit <= MAX_LOG_BYTES:
            raise Invalid(f"limit is a size in bytes: 1 to {MAX_LOG_BYTES}")

        window = limit or DEFAULT_LOG_BYTES
        job = self.job_of(organization_id, app, job).name
        runner = self.runner(organization_id, app)

        if tail:
            chunk = upstream(lambda: runner.log_tail(job, number, node or None, window))
        elif before is not None:
            chunk = upstream(
                lambda: runner.log_before(job, number, before, node or None, window)
            )
        else:
            chunk = upstream(
                lambda: read_log(runner, job, number, start, node or None, window)
            )
            chunk = replace(chunk, start=start)

        text, truncated = capped(strip_console_notes(chunk.text), window)

        return schemas.CiLogChunk(
            text=redact(text),
            next_start=chunk.next_start,
            more=chunk.more,
            truncated=truncated,
            start=chunk.start,
            size=chunk.size,
        )

    def log_download(
        self, organization_id: str, app: App, job: str, number: int
    ) -> Iterator[bytes]:
        """The whole console as it stands, read window by window through the runner's `log_stream` and handed on as each arrives — never held whole."""
        job = self.job_of(organization_id, app, job).name
        runner = self.runner(organization_id, app)

        stream = upstream(
            lambda: iter(runner.log_stream(job, number, 0, None, DOWNLOAD_WINDOW))
        )
        first = upstream(lambda: next(stream, None))

        def texts() -> Iterator[str]:
            if first is None:
                return

            yield text_of(first.text)

            for chunk in stream:
                yield text_of(chunk.text)

        return masked_lines(texts())

    def tests(
        self, organization_id: str, app: App, job: str, number: int
    ) -> schemas.CiTests:
        job = self.job_of(organization_id, app, job).name
        runner = self.runner(organization_id, app)
        report = upstream(lambda: runner.tests(job, number))

        if report is None:
            return schemas.CiTests(report=None)

        return schemas.CiTests(
            report=schemas.CiTestReport(
                total=report.total,
                passed=report.passed,
                failed=report.failed,
                skipped=report.skipped,
                failures=[
                    schemas.CiTestFailure(
                        name=f.name,
                        class_name=f.class_name,
                        message=redact(f.message),
                        stack=redact(capped(f.stack, MAX_STACK)[0]),
                    )
                    for f in report.failures[:MAX_FAILURES]
                ],
            )
        )

    def artifacts(
        self, organization_id: str, app: App, job: str, number: int
    ) -> schemas.CiArtifacts:
        job = self.job_of(organization_id, app, job).name
        runner = self.runner(organization_id, app)

        return schemas.CiArtifacts(
            artifacts=[
                schemas.CiArtifact(path=a.path, size=a.size)
                for a in upstream(lambda: runner.artifacts(job, number))
            ]
        )

    def artifact(
        self, organization_id: str, app: App, job: str, number: int, path: str
    ) -> tuple[schemas.CiArtifact, Iterator[bytes]]:
        """One archived file, only when the run lists it, streamed from the CI."""
        job = self.job_of(organization_id, app, job).name
        runner = self.runner(organization_id, app)
        listed = next(
            (
                a
                for a in upstream(lambda: runner.artifacts(job, number))
                if a.path == path
            ),
            None,
        )

        if listed is None:
            raise NotFound(f"run {number} archived no {path}")

        stream = upstream(lambda: iter(runner.artifact(job, number, path)))
        head = upstream(lambda: next(stream, b""))

        def content() -> Iterator[bytes]:
            if head:
                yield head

            yield from stream

        return schemas.CiArtifact(path=listed.path, size=listed.size), content()
