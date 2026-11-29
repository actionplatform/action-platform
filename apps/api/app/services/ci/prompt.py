"""The failed run brief: one CI run that failed, its failing stage, the tail of its log and how to fix it, as Markdown any coding agent can follow."""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass

from action_platform.core.exception import ActionPlatformError
from action_platform.core.flow import gitflow
from action_platform.core.security.redact import MASK, redact
from app.core.db.models import App, Project
from app.core.errors import Invalid
from app.schemas import SourceCredentials, ci as schemas
from app.services.briefs import Brief, compact, fence, plural, repo_of
from app.services.ci.pipelines import Pipelines
from app.services.workspace.host import host_reader

FAILED = ("failure", "unstable")
FAILED_STAGES = {"failure", "failed", "unstable"}
TAIL_LINES = 150
TAIL_BYTES = 24 * 1024
CONFIG_BYTES = 16 * 1024
MAX_COMMANDS = 25
MAX_CHANGES = 10
MAX_FAILURES = 10
STACK_LINES = 15
KINDS = {
    "jenkins": "Jenkins",
    "github_actions": "GitHub Actions",
    "gitlab_ci": "GitLab CI",
    "bitbucket_pipelines": "Bitbucket Pipelines",
}
CONFIG_FILES = {
    "jenkins": "Jenkinsfile",
    "gitlab_ci": ".gitlab-ci.yml",
    "bitbucket_pipelines": "bitbucket-pipelines.yml",
}
WORKFLOWS = ".github/workflows/"
ANSI = re.compile(r"\x1b\[[0-9;?]*[ -/]*[@-~]")
STAMP = re.compile(r"^(?:\[?\d{4}-\d{2}-\d{2}T[\d:.]+Z\]? |\[?\d{2}:\d{2}:\d{2}\]? )")
COMMANDS = {
    "github_actions": re.compile(r"##\[group\]Run (.+)$"),
    "gitlab_ci": re.compile(r"^\$ (.+)$"),
}
SHELL = re.compile(r"^\++ (.+)$")
SECRET_NAME = re.compile(
    r"(?i)(token|secret|password|passwd|credential|private|api[_-]?key|access[_-]?key)"
)


@dataclass
class LogTail:
    text: str = ""
    commands: list[str] | None = None
    more: bool = False
    start: int = 0
    size: int | None = None
    error: str | None = None


def clean(text: str) -> str:
    return "\n".join(STAMP.sub("", ANSI.sub("", line)) for line in text.splitlines())


def tail_of(text: str) -> tuple[str, bool]:
    lines = text.splitlines()
    out = "\n".join(lines[-TAIL_LINES:])
    data = out.encode("utf-8")

    if len(data) > TAIL_BYTES:
        out = data[-TAIL_BYTES:].decode("utf-8", "ignore")
        out = out[out.find("\n") + 1 :] if "\n" in out else out

    return out, len(out.splitlines()) < len(lines)


def commands_in(text: str, kind: str) -> list[str]:
    pattern = COMMANDS.get(kind, SHELL)
    found: list[str] = []

    for line in text.splitlines():
        match = pattern.search(line.strip())

        if match:
            command = match.group(1).strip()

            if command in found:
                found.remove(command)

            found.append(command)

    return found[-MAX_COMMANDS:]


def parameter(name: str, value: str) -> str:
    return MASK if SECRET_NAME.search(name) else redact(value)


def failed_stages(stages: Sequence[schemas.CiStage]) -> list[schemas.CiStage]:
    failed = [s for s in stages if s.status.lower() in FAILED_STAGES]
    parents = {s.parent_id for s in failed if s.parent_id}

    return [s for s in failed if s.id not in parents]


class CiFixPrompt:
    def __init__(self, pipelines: Pipelines) -> None:
        self.pipelines = pipelines
        self.db = pipelines.ci.db
        self.rules = gitflow.current()
        self.tools: set[str] = set()

    def build(self, organization_id: str, app: App, job: str, number: int) -> str:
        detail = self.pipelines.run(organization_id, app, job, number)
        run = detail.run

        if run.status not in FAILED:
            raise Invalid(
                f"run {number} is {run.status}: the brief is for a failed run"
            )

        kind = self.pipelines.ci.kind_of(organization_id, app)
        project = self.db.get(Project, app.project_id)
        repo = repo_of(self.db, app, self.rules)
        stages = failed_stages(detail.stages or [])
        log = self._log(organization_id, app, detail, kind)
        failures = self._failures(organization_id, app, detail)
        config = self._config(organization_id, app, kind, run)

        try:
            language = self.pipelines.context.config_of(app).language
        except ActionPlatformError:
            language = ""

        label = KINDS.get(kind, kind)
        brief = Brief(f"Fix the failed CI run #{run.number} of {app.name}", self.rules)
        brief.goal(*self._goal(app, detail, label, stages))
        brief.context(*self._context(label))
        brief.facts(
            "The run", self._run(app, project, repo.url, detail, kind, label), keep=True
        )
        brief.facts("Failed stages", self._stages(detail, stages))
        brief.facts("Failed tests", failures)
        brief.facts("Log tail", self._tail(log, app, run, stages, kind), keep=True)
        brief.section(
            "Reproduce locally", self._reproduce(run, language, log, config, kind)
        )
        self._ship(brief, app, run, repo.base)
        brief.gitflow(
            issue="One issue for this failure on the app's repository (or reference the platform issue if one exists). One branch and one pull request for the fix; never mix it with other work.",
            kinds=("bugfix", "hotfix"),
            purpose="the fix (`hotfix` only when the failure is on a released line that needs a patch release)",
            example="bugfix/123-fix-failing-tests",
            base=f"Base branch of your branch and of the PR: `{repo.base}`. Default branch: `{repo.default}`.",
            commit="The fix uses `fix(<scope>): <what was broken> (#<issue>)`",
            pr="Open the PR against the base branch, say in its description which run failed and why, and wait for CI to be green.",
        )
        self._verify(brief, app, run)
        brief.checklist(
            "Cause found in the log, the failed tests or the CI configuration, not guessed.",
            "Failure reproduced locally with the same commands, or the reason it cannot be said in the PR.",
            "Smallest fix that makes the failed stage pass; no test skipped, deleted or weakened.",
            "Branch `<kind>/<issue>-<slug>` from the base branch, Conventional Commits, no attribution lines, no secrets.",
            "PR opened against the base branch, the failed run named in its description.",
            "The pipeline is green on the branch and on the PR.",
        )
        self.tools = brief.tools

        return brief.markdown()

    def _log(
        self,
        organization_id: str,
        app: App,
        detail: schemas.CiRunDetail,
        kind: str,
    ) -> LogTail:
        if not detail.supports.log:
            return LogTail(error=f"{KINDS.get(kind, kind)} does not serve this log")

        try:
            chunk = self.pipelines.log(
                organization_id, app, detail.run.job, detail.run.number, tail=True
            )
        except ActionPlatformError as e:
            return LogTail(error=str(e))

        text = clean(chunk.text)

        return LogTail(
            text=text,
            commands=commands_in(text, kind),
            more=chunk.more,
            start=chunk.start,
            size=chunk.size,
        )

    def _failures(
        self, organization_id: str, app: App, detail: schemas.CiRunDetail
    ) -> list[str]:
        if not detail.supports.tests:
            return []

        try:
            report = self.pipelines.tests(
                organization_id, app, detail.run.job, detail.run.number
            ).report
        except ActionPlatformError:
            return []

        if report is None or not report.failures:
            return []

        out = [
            f"{plural(report.failed, 'test')} failed of {report.total} ({report.skipped} skipped). The first ones:",
            "",
        ]

        for n, failure in enumerate(report.failures[:MAX_FAILURES], 1):
            where = f" ({failure.class_name})" if failure.class_name else ""
            out.append(f"### {n}. {failure.name}{where}")

            if failure.message:
                out.append(f"- Message: {compact(failure.message, 400)}")

            stack = "\n".join(failure.stack.splitlines()[:STACK_LINES])

            if stack.strip():
                out += fence(stack)

            out.append("")

        return out

    def _config(
        self, organization_id: str, app: App, kind: str, run: schemas.CiPipelineRun
    ) -> tuple[str, str] | None:
        path = CONFIG_FILES.get(kind)

        if kind == "github_actions" and run.job.endswith((".yml", ".yaml")):
            path = WORKFLOWS + run.job.rsplit("/", 1)[-1]

        ref = run.sha or run.branch

        if not path or not ref:
            return None

        directory = self.pipelines.ci.directory
        creds = directory.credentials_for(
            organization_id, directory.app_host_id(organization_id, app)
        )
        repo = self.pipelines.context.repo_of(app)
        reader = host_reader(
            SourceCredentials(**creds.as_dict()) if creds else None, repo
        )

        if reader is None:
            return None

        try:
            text = reader.file(repo, ref, path)
        except ActionPlatformError:
            return None

        if not text:
            return None

        data = text.encode("utf-8")

        if len(data) > CONFIG_BYTES:
            text = (
                data[:CONFIG_BYTES].decode("utf-8", "ignore")
                + "\n[cut: read the whole file in the repository]"
            )

        return path, redact(text)

    def _goal(
        self,
        app: App,
        detail: schemas.CiRunDetail,
        label: str,
        stages: list[schemas.CiStage],
    ) -> list[str]:
        run = detail.run
        where = f" at {', '.join(f'`{s.name}`' for s in stages)}" if stages else ""

        return [
            f"Run #{run.number} of the {label} job `{detail.job.name or detail.job.label}` of `{app.name}` ended `{run.status}`{where}, on `{run.branch or 'an unknown ref'}`.",
            "",
            "Find the cause from the facts below, fix it in the code (or in the CI configuration when that is what broke), and ship the fix as one pull request whose pipeline is green. Do not re-run the pipeline hoping it passes, and do not skip, delete or weaken a test to get it green.",
        ]

    def _context(self, label: str) -> list[str]:
        return [
            f"Action Platform manages a project made of apps (repositories), each with git-flow rules, releases and deployments. It reads the app's pipelines live from its CI, here {label}, with the credentials it holds; this brief is generated from that run: its stages, the tail of its log and its test report.",
            "",
            "- Secrets: known secret shapes in the log, the parameters and the CI configuration are masked as `****`. A masked value is not the cause; never try to recover it.",
            "- The log tail is the end of the run's log, where a failure is usually reported; earlier lines can be read through the platform.",
            "- Every command named below comes from the run's log or the app's CI configuration. Nothing else is assumed about how the app builds.",
        ]

    def _run(
        self,
        app: App,
        project: Project | None,
        url: str,
        detail: schemas.CiRunDetail,
        kind: str,
        label: str,
    ) -> list[str]:
        run = detail.run
        out = [
            f"- App: `{app.name}`"
            + (f", project `{project.name}`" if project else "")
            + f". App id for the platform's tools: `{app.registry_id}`.",
            f"- Repository: {url or 'ask the platform for the URL'}",
            f"- Runner: {label} (`{kind}`).",
            f"- Job: {detail.job.label} `{detail.job.name}`"
            if detail.job.name
            else f"- Job: {detail.job.label}",
            f"- Run: #{run.number}, status `{run.status}`"
            + (f", {run.url}" if run.url else "")
            + ".",
            f"- Ref: `{run.branch}`." if run.branch else "- Ref: not reported.",
            f"- Commit: `{run.sha}`." if run.sha else "- Commit: not reported.",
        ]

        if detail.causes or run.trigger:
            out.append(
                f"- Started by: {'; '.join(detail.causes) if detail.causes else run.trigger}."
            )

        if run.started_at:
            out.append(f"- Started: {run.started_at.strftime('%Y-%m-%d %H:%M UTC')}.")

        if detail.parameters:
            out.append(
                "- Parameters: "
                + ", ".join(
                    f"`{k}={parameter(k, v)}`"
                    for k, v in sorted(detail.parameters.items())
                )
                + "."
            )

        if detail.changes:
            out.append("- Changes in this run:")
            out += [
                f"  - `{c.sha[:12]}` {compact(c.message, 120)}"
                + (f" ({c.author})" if c.author else "")
                for c in detail.changes[:MAX_CHANGES]
            ]

        return out

    def _stages(
        self, detail: schemas.CiRunDetail, stages: list[schemas.CiStage]
    ) -> list[str]:
        if detail.stages is None:
            return ["The CI does not report stages for this run: read the log tail."]

        if not stages:
            return [
                "No stage is marked failed: the run failed outside them (setup, a post step, a timeout) or ended unstable. Read the log tail."
            ]

        names = {s.id: s.name for s in detail.stages}

        return [
            f"- `{s.name}`"
            + (f" (in `{names[s.parent_id]}`)" if s.parent_id in names else "")
            + f": {s.status.lower()}, node `{s.id}`"
            for s in stages
        ]

    def _tail(
        self,
        log: LogTail,
        app: App,
        run: schemas.CiPipelineRun,
        stages: list[schemas.CiStage],
        kind: str,
    ) -> list[str]:
        if log.error:
            return [f"The log could not be read: {log.error}."]

        if not log.text.strip():
            return ["The log is empty."]

        text, cut = tail_of(log.text)
        where = (
            f"bytes {log.start} to {log.size} of {log.size}"
            if log.size is not None
            else (f"from byte {log.start}" if log.start else "from its start")
        )
        node = (
            f" or `node` set to a failed stage's node ({', '.join(f'`{s.id}`' for s in stages)}) to read only that stage"
            if stages and kind != "jenkins"
            else ""
        )
        out = [
            f"The last {plural(len(text.splitlines()), 'line')} the platform read ({where}), secrets masked:",
            "",
            *fence(text),
            "",
        ]

        if cut or log.start or log.more:
            out.append(
                f"Read more with `get_ci_run_log` (id `{app.registry_id}`, number {run.number}, job `{run.job}`, `start` an earlier offset){node}."
            )

        return out

    def _reproduce(
        self,
        run: schemas.CiPipelineRun,
        language: str,
        log: LogTail,
        config: tuple[str, str] | None,
        kind: str,
    ) -> list[str]:
        ref = run.sha or run.branch
        out = [
            f"Check out {f'`{ref}`' if ref else 'the commit the run built'} and run what the failed stage ran, in the same order. Use only the commands below or those the repository's CI configuration and docs define; do not invent others."
        ]

        if language:
            out.append(f"- Language (platform.toml): `{language}`.")

        out.append("")

        if log.commands:
            out += ["Commands the run executed, from its log, last ones last:", ""]
            out += fence("\n".join(log.commands), "sh")
            out.append("")

        if config:
            path, text = config
            out += [f"The CI configuration `{path}` at the run's commit:", ""]
            out += fence(text, "groovy" if path == "Jenkinsfile" else "yaml")
            out.append("")

        if not log.commands and not config:
            out += [
                "Neither the log nor a CI configuration the platform could read names the commands: open the repository's CI configuration (`Jenkinsfile`, `.github/workflows/`, `.gitlab-ci.yml`, `bitbucket-pipelines.yml`) and run the steps of the failed stage.",
                "",
            ]

        out.append(
            "Steps that only make sense on the CI (deploys, publishing, uploads, steps that need the CI's secrets) are not to be run locally; reproduce the build and test steps."
        )

        return out

    def _ship(
        self, brief: Brief, app: App, run: schemas.CiPipelineRun, base: str
    ) -> None:
        brief.platform(
            [
                (
                    "get_ci_run_log",
                    f"read more of this run's log: id `{app.registry_id}`, number {run.number}, job `{run.job}`, from an offset with `start`, one stage with `node`.",
                ),
                (
                    "get_app_ci",
                    "the app's CI link and its latest runs; `sync=true` imports the newest first.",
                ),
                (
                    "start_branch",
                    f"start the fix branch: kind `bugfix`, `code` the issue number; it branches from `{base}` and pushes it. Check it out in your working copy and commit the fix there.",
                ),
                (
                    "push_branch",
                    f"push your commits through the platform: `id={app.registry_id}`, `project` your working copy; it audits git-flow, never forces and records who pushed (`app.flow`). From a terminal, `action-platform push` does the same. Ask before calling.",
                ),
                (
                    "write_manifest",
                    "only when the fix is in `platform.toml`: replace it, then commit it with `commit_changes`.",
                ),
                (
                    "commit_changes",
                    "commits what `write_manifest`, `set_cloud` or `add_service` changed; `pull_request=true` opens the PR in the same call.",
                ),
                (
                    "sync_app",
                    "fast-forward the platform's clone to your pushed branch before the audit.",
                ),
                (
                    "gitflow_audit",
                    "check the branch name and the commits against git-flow and Conventional Commits.",
                ),
                (
                    "propose_pull_request",
                    "compute the PR (target, title, body, commits) and show it to the user.",
                ),
                (
                    "open_pull_request",
                    "open it once the user approved the preview.",
                ),
                (
                    "get_ci_checks",
                    "the checks of the PR (pass its number) or the branch, with the run and job to read when one fails.",
                ),
                (
                    "run_ci",
                    "start the pipeline on your branch when it does not start on push; it runs whatever the pipeline does, so ask first.",
                ),
            ],
            heading="Ship the fix through the platform",
        )

    def _verify(self, brief: Brief, app: App, run: schemas.CiPipelineRun) -> None:
        brief.verification(
            "- Before pushing, the commands of the failed stage pass locally.",
            f"- After pushing, the pipeline on your branch is green: {brief.tool('get_ci_checks')} with the PR number, or {brief.tool('get_app_ci')} with `sync=true` for the newest runs of `{run.job}`.",
            f"- If it fails again, read the new run's log with {brief.tool('get_ci_run_log')} (without `number` it reads the latest failed run of `{app.name}`) and repeat; do not merge on red.",
        )
