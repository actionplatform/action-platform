"""The failed deploy brief: one deployment's error, logs, readiness, CI run and last good deploy as a Markdown brief any coding agent can follow."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session as DbSession

from action_platform.core.exception import ActionPlatformError
from action_platform.core.flow import gitflow
from action_platform.core.security.redact import redact
from action_platform.core.targets import TargetSpec
from app.core.db.models import App, Deployment, Job, JobLog, Release
from app.core.db.models.deployments import SHIPPED_STATUSES
from app.core.errors import NotFound
from app.repositories.releases import ReadinessStore, verdict
from app.services.briefs import Brief, compact, day, fence, plural, repo_of
from app.services.ci.pipelines import Pipelines

FAILED = ("failure", "rolled_back")
SUCCEEDED = SHIPPED_STATUSES
JOB_LINES = 80
CI_LINES = 120
TAIL_BYTES = 16 * 1024
ERROR_BYTES = 4000
STAGE_FAILED = ("failure", "failed", "unstable", "aborted")


def tail(text: str, lines: int, limit: int = TAIL_BYTES) -> tuple[str, int]:
    """The last `lines` lines of `text` within `limit` bytes, masked, and how many lines were left out."""
    rows = redact(text).rstrip("\n").splitlines()
    kept = rows[-lines:]

    while len(kept) > 1 and len("\n".join(kept).encode("utf-8")) > limit:
        kept = kept[1:]

    body = "\n".join(kept)

    if len(body.encode("utf-8")) > limit:
        body = body.encode("utf-8")[-limit:].decode("utf-8", "ignore")

    return body, len(rows) - len(kept)


@dataclass
class CiFacts:
    job: str = ""
    number: int | None = None
    url: str | None = None
    status: str = ""
    stage: str | None = None
    node: str | None = None
    log: str = ""
    skipped: int = 0
    error: str | None = None


class DeployFixPrompt:
    def __init__(self, db: DbSession, pipelines: Pipelines | None = None) -> None:
        self.db = db
        self.pipelines = pipelines
        self.rules = gitflow.current()

    def build(self, organization_id: str, app: App, deployment_id: str) -> str:
        row = self.db.get(Deployment, deployment_id)

        if row is None or row.app_id != app.id:
            raise NotFound("deployment not found")

        spec = self._spec(app, row.target)
        release = self.db.get(Release, row.release_id) if row.release_id else None
        tag = release.tag if release else f"v{row.version}"
        repo = repo_of(self.db, app, self.rules)
        ci = self._ci(organization_id, app, row, spec)
        previous = self._previous(row)
        failed = row.status in FAILED
        where = f" to {row.stage}" if row.stage else ""
        brief = Brief(
            f"{'Fix the failed' if failed else 'Review the'} deploy of {app.name} {tag}{where}",
            self.rules,
        )
        brief.goal(*self._goal(app, row, tag, failed))
        brief.context(*self._context())
        brief.facts(
            "Deployment", self._deployment(app, row, spec, tag, repo), keep=True
        )
        brief.facts("Error", self._error(row))
        brief.facts(
            f"Platform job log (last {JOB_LINES} lines)", self._job_log(row, brief)
        )
        brief.facts(
            f"Readiness of {tag}{' for ' + row.stage if row.stage else ''}",
            self._readiness(release, row.stage, brief),
        )
        brief.facts("CI run", self._ci_lines(spec, ci, brief))
        brief.facts(
            "Last successful deploy of this target", self._previous_lines(previous)
        )
        brief.section("Next steps", self._steps(app, row, tag, ci, previous, brief))
        self._rules(brief, repo.base)
        self._verify(brief, app, row)
        brief.checklist(
            "Cause found from the error, the logs and the readiness checks, not guessed.",
            "Code or configuration fix on a `<kind>/<issue>-<slug>` branch, PR merged with CI green; nothing committed to a protected branch.",
            "New release cut through the platform when the fix changed the repository.",
            "Readiness of the release for the stage is ok before the deploy.",
            "Deploy dry run shown and approved, then the deploy ran and succeeded.",
            "No secrets printed, logged or committed.",
        )
        self.tools = brief.tools

        return brief.markdown()

    def _spec(self, app: App, name: str) -> TargetSpec | None:
        if self.pipelines is None:
            return None

        try:
            targets = self.pipelines.context.config_of(app).targets
        except ActionPlatformError:
            return None

        return next((t for t in targets if t.name == name), None)

    def _goal(self, app: App, row: Deployment, tag: str, failed: bool) -> list[str]:
        stage = row.stage or "its stage"

        if not failed:
            return [
                f"This deployment did not fail: its status is `{row.status}`. There is nothing to fix; the facts below describe it as it is. Stop here unless the user asks for something else.",
            ]

        return [
            f"The deploy of `{app.name}` {tag} to target `{row.target}` ({stage}) failed. Find the cause from the facts below, fix it, and get a working release deployed to {stage}.",
            "",
            "Work in order: diagnose, fix on a branch, release, redeploy. Do not redeploy blindly: a redeploy of the same release only helps when the cause was outside the repository (credentials, quota, the destination) and has been fixed.",
        ]

    def _context(self) -> list[str]:
        return [
            "Action Platform manages apps (repositories) with git-flow rules, releases and deployments to scopes (stages such as dev, staging, prod). A deployment is one release arriving at one deploy target of the app. A target is run by the platform's worker (`platform`), by the repository's own CI the platform dispatches or observes (`github_actions`, `gitlab_ci`, a CI server such as `jenkins`) or by hand (`manual`). Before a deploy the platform checks the release's readiness for the stage; a blocked readiness makes the deploy refuse that stage. This brief is generated from the platform's records of this deployment.",
            "",
            "- Secrets in the logs below are masked as `****`. Never try to recover them; ask the user if a credential is the cause.",
        ]

    def _deployment(
        self, app: App, row: Deployment, spec: TargetSpec | None, tag: str, repo: Any
    ) -> list[str]:
        run_by = spec.run_by if spec else row.executor
        out = [
            f"- App: `{app.name}` (app id for the MCP tools: `{app.registry_id}`)",
            f"- Repository: {repo.url or 'ask the platform for the URL'}; default branch `{repo.default}`, integration branch `{repo.base}`",
            f"- Target: `{row.target}`, kind `{row.kind}`, run by `{run_by}`"
            + (f", workflow `{spec.workflow}`" if spec and spec.workflow else "")
            + (f", job `{spec.job}`" if spec and spec.job else ""),
            f"- Stage: `{row.stage or 'none'}`",
            f"- Version: `{row.version}`, release tag `{tag}`"
            + (f", commit `{row.sha}`" if row.sha else ""),
            f"- Status: `{row.status}`, executed by `{row.executor}`",
            f"- Started: {day(row.started_at)}; finished: {day(row.finished_at)}",
            f"- Deployment id: `{row.id}`"
            + (f"; job id: `{row.job_id}`" if row.job_id else ""),
        ]

        if row.actor:
            out.append(f"- Started by: {row.actor}")

        if row.url:
            out.append(f"- URL: {row.url}")

        if spec is None:
            out.append(
                "- The target is no longer in the app's configuration: it was renamed or removed after this deploy."
            )

        return out

    def _error(self, row: Deployment) -> list[str]:
        job = self.db.get(Job, row.job_id) if row.job_id else None
        text = row.error or (job.error if job else None)

        if not text:
            return []

        body, _ = tail(text, 200, ERROR_BYTES)

        return fence(body)

    def _job_log(self, row: Deployment, brief: Brief) -> list[str]:
        if not row.job_id:
            return []

        lines = list(
            self.db.scalars(
                select(JobLog.line)
                .where(JobLog.job_id == row.job_id)
                .order_by(JobLog.seq.desc())
                .limit(JOB_LINES)
            )
        )

        if not lines:
            return []

        body, _ = tail("\n".join(reversed(lines)), JOB_LINES)

        return [
            f"The worker's own log for job `{row.job_id}`. The whole log: {brief.tool('job_logs')} with job_id `{row.job_id}`.",
            "",
            *fence(body),
        ]

    def _readiness(
        self, release: Release | None, stage: str | None, brief: Brief
    ) -> list[str]:
        if release is None or not stage:
            return [
                "No release or stage recorded for this deployment: no readiness to show."
            ]

        found = ReadinessStore(self.db).get(release.id, stage)

        if found is None:
            return [
                f"Never checked. {brief.tool('recheck_readiness')} queues a check; {brief.tool('release_readiness')} reads it."
            ]

        state = verdict(found)
        checks = ReadinessStore.checks_of(found)
        failing = [c for c in checks if not c.get("ok")]
        out = [
            f"Verdict: `{state}` (checked {day(found.checked_at)}), {plural(len(checks), 'check')}, {len(failing)} failing.",
            "",
        ]

        for check in failing:
            fix = f" Fix: {compact(str(check['fix']), 200)}" if check.get("fix") else ""
            target = f" [{check['target']}]" if check.get("target") else ""
            out.append(
                f"- `{check.get('id', '?')}`{target} ({check.get('severity', 'error')}): {compact(redact(str(check.get('detail') or '')), 300)}.{fix}"
            )

        if not failing:
            out.append(
                "Every check passed: the cause is not in the release's configuration as the platform checks it."
            )

        return out

    def _ci(
        self,
        organization_id: str,
        app: App,
        row: Deployment,
        spec: TargetSpec | None,
    ) -> CiFacts | None:
        if (
            self.pipelines is None
            or spec is None
            or spec.platform
            or spec.run_by == "manual"
        ):
            return None

        facts = CiFacts()

        try:
            runs = self.pipelines.deploy_runs(
                organization_id,
                app,
                row.stage,
                row.version,
                row.started_at,
                row.finished_at,
                [row.url] if row.url else [],
            ).runs
        except ActionPlatformError as e:
            facts.error = str(e)
            return facts

        found = next((r.run for r in runs if r.target == row.target), None)

        if found is None:
            facts.error = "the CI lists no run of this target that shipped this version at that time"
            return facts

        facts.job, facts.number, facts.url, facts.status = (
            found.job,
            found.number,
            found.url,
            found.status,
        )

        try:
            detail = self.pipelines.run(organization_id, app, found.job, found.number)
            facts.status = detail.run.status
            stages = detail.stages or []
            parents = {s.parent_id for s in stages if s.parent_id}
            bad = [s for s in stages if s.status in STAGE_FAILED]
            leaf = [s for s in bad if s.id not in parents] or bad

            if leaf:
                facts.stage, facts.node = leaf[0].name, leaf[0].id

            chunk = self.pipelines.log(
                organization_id,
                app,
                found.job,
                found.number,
                node=facts.node,
                tail=True,
            )
            facts.log, facts.skipped = tail(chunk.text, CI_LINES)
        except ActionPlatformError as e:
            facts.error = str(e)

        return facts

    def _ci_lines(
        self, spec: TargetSpec | None, ci: CiFacts | None, brief: Brief
    ) -> list[str]:
        if ci is None:
            if spec is not None and spec.platform:
                return [
                    "The target is run by the platform's worker: no CI run. The platform job log above is the deploy's log."
                ]

            return []

        out: list[str] = []

        if ci.number is not None:
            out.append(
                f"- Run `{ci.job}` #{ci.number}, status `{ci.status}`"
                + (f": {ci.url}" if ci.url else "")
            )

            if ci.stage:
                out.append(f"- Failed stage or job: `{ci.stage}` (node `{ci.node}`)")

            out.append(
                f"- The whole log: {brief.tool('get_ci_run_log')} with number {ci.number}, job `{ci.job}`"
                + (f", node `{ci.node}`" if ci.node else "")
                + "."
            )

        if ci.error:
            out.append(
                f"- The CI did not answer everything: {compact(redact(ci.error), 300)}"
            )

        if ci.log:
            more = f", {ci.skipped} earlier lines left out" if ci.skipped else ""
            out += [
                "",
                f"Tail of the {'failed stage' if ci.stage else 'run'}'s log (last {CI_LINES} lines{more}):",
                "",
                *fence(ci.log),
            ]

        return out

    def _previous(self, row: Deployment) -> Deployment | None:
        query = select(Deployment).where(
            Deployment.app_id == row.app_id,
            Deployment.target == row.target,
            Deployment.status.in_(SUCCEEDED),
            Deployment.id != row.id,
        )

        query = query.where(
            Deployment.stage == row.stage
            if row.stage is not None
            else Deployment.stage.is_(None)
        )

        if row.started_at is not None:
            query = query.where(Deployment.started_at < row.started_at)

        return self.db.scalar(
            query.order_by(Deployment.started_at.desc().nullslast()).limit(1)
        )

    def _previous_lines(self, previous: Deployment | None) -> list[str]:
        if previous is None:
            return [
                "None recorded for this target and stage: this may be its first deploy, so look for a setup problem (credentials, permissions, missing configuration) as much as a code one."
            ]

        out = [
            f"- Version `{previous.version}`, status `{previous.status}`, {day(previous.started_at)}"
            + (f", commit `{previous.sha}`" if previous.sha else "")
        ]

        if previous.url:
            out.append(f"- URL: {previous.url}")

        out.append(
            "- Compare it with the failed version: the change between the two releases is the first suspect."
        )

        return out

    def _steps(
        self,
        app: App,
        row: Deployment,
        tag: str,
        ci: CiFacts | None,
        previous: Deployment | None,
        brief: Brief,
    ) -> list[str]:
        id = f"`{app.registry_id}`"
        stage = f"`{row.stage}`" if row.stage else "the stage"
        read = [
            f"{brief.tool('diagnose')} with id {id}"
            + (f" and stage {stage}" if row.stage else "")
        ]

        if row.job_id:
            read.append(f"{brief.tool('job_logs')} for job `{row.job_id}`")

        if ci is not None and ci.number is not None:
            read.append(f"{brief.tool('get_ci_run_log')} for run #{ci.number}")

        read.append(
            f"{brief.tool('release_readiness')} for tag `{tag}`"
            + (f", scope {stage}" if row.stage else "")
        )
        compare = (
            f" Compare with the last good release `{previous.version}`."
            if previous
            else ""
        )

        lines = [
            "Act on the platform only through the tools of its `action-platform` MCP server, never its HTTP API or the code host's API directly. Before anything that leaves the machine (push, pull request, release, deploy) show the user what will happen and wait for an explicit yes; `release` and `deploy` answer a dry run until called again with `dry_run=false`.",
            "",
            f"1. Diagnose. Read what is live and why it failed: {', '.join(read)}.{compare} Name the cause in one sentence before changing anything.",
            f"2. Fix on a branch. A code fix: in your checkout of the repository, on a git-flow branch from the integration branch, with a pull request (rules below). A fix of the app's `platform.toml` (targets, stages, services): {brief.tool('start_branch')}, then {brief.tool('read_manifest')} and {brief.tool('write_manifest')}, then {brief.tool('commit_changes')} with branch_kind, branch_code and pull_request=true. A cause outside the repository (an expired credential, a quota, the destination down): tell the user what to change; nothing to commit.",
            f"3. Release. Once the fix is merged, cut a new release with {brief.tool('release')} (dry run first, then dry_run=false; stable versions come from the default branch). Skip this when nothing in the repository changed.",
            f"4. Check readiness. {brief.tool('recheck_readiness')} for the new tag and {stage}, follow it with {brief.tool('job_status')}, then read {brief.tool('release_readiness')}; it must say `ok`.",
            f"5. Redeploy. {brief.tool('deploy')} with id {id}, stage {stage} and the version to ship: dry run first, show it, then dry_run=false. Follow the job with {brief.tool('job_logs')} until it ends.",
        ]

        return lines

    def _rules(self, brief: Brief, base: str) -> None:
        brief.gitflow(
            issue="One issue for this failure on the app's repository (or reference the platform issue if one exists), one branch and one pull request for its fix.",
            kinds=("bugfix", "hotfix"),
            purpose="a deploy fix",
            example="bugfix/123-fix-deploy",
            base=f"Base branch of your branch and of the PR: `{base}`.",
            commit="A deploy fix uses `fix(deploy): read the region from the stage`",
            pr="Open the PR against the base branch, quote the error it fixes in its description, and wait for CI to be green.",
        )

    def _verify(self, brief: Brief, app: App, row: Deployment) -> None:
        stage = f" and stage `{row.stage}`" if row.stage else ""
        brief.verification(
            f"- {brief.tool('list_deployments')} with sync=true shows a new deployment of target `{row.target}`{stage} in status `success` or `verified`.",
            f"- {brief.tool('diagnose')} for `{app.registry_id}`{stage} reports it healthy at the new version.",
            "- If it fails again, start over from step 1 with the new deployment's Copy prompt; do not retry the same release unchanged.",
        )
