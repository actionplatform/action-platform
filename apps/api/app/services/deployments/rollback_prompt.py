"""The rollback brief: what one deploy target runs in one scope, the releases it ran before, what going back undoes and the platform's steps to ship the earlier release again."""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from functools import cmp_to_key

from sqlalchemy import select
from sqlalchemy.orm import Session as DbSession

from action_platform.abc.source_host import ListsChangedFiles
from action_platform.core import rest
from action_platform.core.exception import ActionPlatformError
from action_platform.core.flow import gitflow
from action_platform.core.security.redact import redact
from action_platform.core.targets import TargetSpec
from action_platform.core.vulnerabilities.packages import compare
from app.core.auth.crypto import Sealer
from app.core.db.models import App, Deployment, Release, Scope
from app.core.errors import NotFound
from app.core.shared.urls import GitUrl
from app.repositories.releases.store import tag_of
from app.schemas import SourceCredentials
from app.services.briefs import Brief, compact, day, fence, plural, repo_of
from app.services.integrations.hosts.directory import IntegrationsDirectory
from app.services.workspace.app_context import AppContext
from app.services.workspace.host import host_reader

log = logging.getLogger(__name__)

SHIPPED = ("verified", "success")
NAMED = ("list_deployments", "list_scopes", "deploy", "job_status", "diagnose")
EARLIER = 5
NOTE_LINES = 8
SHOWN_FILES = 25
STRICT = ("medium", "high", "critical")
MIGRATION_PATH = re.compile(r"(?:^|/)(?:alembic/versions|migrations?|db/migrate)/")
MIGRATION_WORDS = re.compile(r"(?i)\b(?:migrat\w*|alembic|schema|database)\b")
CHECK_PATHS = "alembic/versions '*migrations/*' '*migration/*' db/migrate"


@dataclass
class Shipped:
    row: Deployment
    tag: str
    release: Release | None


@dataclass
class Migrations:
    files: list[str] | None = None
    why: str = ""
    notes: list[tuple[str, str]] = field(default_factory=list)


def _when(row: Deployment):
    return row.finished_at or row.started_at or row.synced_at


class RollbackPrompt:
    def __init__(
        self, db: DbSession, sealer: Sealer | None, context: AppContext
    ) -> None:
        self.db = db
        self.sealer = sealer
        self.context = context
        self.rules = gitflow.current()
        self.tools: set[str] = set()

    def build(
        self, organization_id: str, app: App, target: str, stage: str | None
    ) -> str:
        config = self.context.config_of(app)
        spec = next((t for t in config.targets if t.name == target), None)

        if spec is None:
            raise NotFound(f"no deploy target named {target!r}")

        stage = stage or None
        rows = self._rows(app, spec, stage)
        shipped = [self._shipped(r, spec) for r in rows if r.status in SHIPPED]
        current = shipped[0] if shipped else None
        earlier = self._earlier(shipped)
        latest = rows[0] if rows else None
        goal = earlier[0] if earlier else None
        undone = self._undone(app, spec, goal, current)
        migrations = (
            self._migrations(organization_id, app, goal, current, undone)
            if goal and current
            else Migrations()
        )
        others = (
            []
            if spec.observed
            else [
                t.name
                for t in config.targets
                if t.name != spec.name
                and (t.platform or t.dispatched)
                and (stage is None or t.serves(stage))
            ]
        )
        criticality = self._criticality(app, stage)
        repo = repo_of(self.db, app, self.rules)
        where = f"`{stage}`" if stage else "the scope it serves"

        brief = Brief(f"Roll back `{spec.name}` in {where} of {app.name}", self.rules)
        brief.tools.update(NAMED)
        self.tools = brief.tools
        brief.goal(*self._goal(app, spec, stage, current, goal, latest))
        brief.context(*self._context())
        brief.facts(
            "Target",
            self._target(app, spec, stage, repo.url, criticality, others),
            keep=True,
        )
        brief.facts("Running now", self._running(current, latest), keep=True)
        brief.facts(
            "Earlier successful releases (newest first)",
            self._earlier_lines(earlier),
            keep=True,
        )
        brief.facts("What the rollback undoes", self._undone_lines(undone, goal))
        brief.facts(
            "Migrations between them", self._migration_lines(migrations, goal, current)
        )
        brief.section(
            "Risks",
            self._risks(
                spec, stage, current, goal, latest, migrations, others, criticality
            ),
        )

        if goal and current:
            self._steps(brief, app, spec, stage, goal, current)

        brief.section("Rules you must follow", self._rules())
        self._verify(brief, app, spec, stage, goal)

        return brief.markdown()

    def _rows(self, app: App, spec: TargetSpec, stage: str | None) -> list[Deployment]:
        query = select(Deployment).where(
            Deployment.app_id == app.id, Deployment.target == spec.name
        )
        query = query.where(
            Deployment.stage == stage if stage else Deployment.stage.is_(None)
        )

        return sorted(self.db.scalars(query), key=_when, reverse=True)

    def _shipped(self, row: Deployment, spec: TargetSpec) -> Shipped:
        release = self.db.get(Release, row.release_id) if row.release_id else None
        tag = release.tag if release else tag_of(spec.component, row.version)

        return Shipped(row, tag, release)

    @staticmethod
    def _earlier(shipped: list[Shipped]) -> list[Shipped]:
        if not shipped:
            return []

        seen = {shipped[0].row.version}
        out: list[Shipped] = []

        for one in shipped[1:]:
            if one.row.version in seen:
                continue

            seen.add(one.row.version)
            out.append(one)

            if len(out) == EARLIER:
                break

        return out

    def _undone(
        self,
        app: App,
        spec: TargetSpec,
        goal: Shipped | None,
        current: Shipped | None,
    ) -> list[Release]:
        if goal is None or current is None:
            return []

        low, high = goal.row.version, current.row.version

        if compare(low, high) >= 0:
            return [current.release] if current.release else []

        rows = self.db.scalars(
            select(Release).where(
                Release.app_id == app.id,
                Release.component == spec.component,
                Release.draft.is_(False),
            )
        )
        found = [
            r
            for r in rows
            if compare(r.version, low) > 0 and compare(r.version, high) <= 0
        ]

        return sorted(found, key=cmp_to_key(lambda a, b: compare(b.version, a.version)))

    def _criticality(self, app: App, stage: str | None) -> str | None:
        if not stage:
            return None

        return self.db.scalar(
            select(Scope.criticality).where(Scope.app_id == app.id, Scope.name == stage)
        )

    def _migrations(
        self,
        organization_id: str,
        app: App,
        goal: Shipped,
        current: Shipped,
        undone: list[Release],
    ) -> Migrations:
        found = Migrations(
            notes=[
                (r.tag, compact(line, 200))
                for r in undone
                for line in (r.body or "").splitlines()
                if MIGRATION_WORDS.search(line)
            ][:NOTE_LINES]
        )
        files, found.why = self._changed(organization_id, app, goal.tag, current.tag)

        if files is not None:
            found.files = sorted(p for p in files if MIGRATION_PATH.search(p))

        return found

    def _changed(
        self, organization_id: str, app: App, base: str, head: str
    ) -> tuple[list[str] | None, str]:
        if compare(base, head) >= 0:
            return None, "the earlier release is not older than the one running"

        directory = IntegrationsDirectory(self.db, self.sealer)
        creds = directory.credentials_for(
            organization_id, directory.app_host_id(organization_id, app)
        )
        credentials = SourceCredentials(**creds.as_dict()) if creds else None
        url = repo_of(self.db, app, self.rules).url
        repo = GitUrl(url).repo or ""
        reader = host_reader(credentials, repo)

        if not isinstance(reader, ListsChangedFiles):
            kind = credentials.kind if credentials else "no connected code host"

            return (
                None,
                f"the platform cannot list the files two tags differ by on {kind}",
            )

        try:
            files = reader.changed_files(repo, base, head)
        except (ActionPlatformError, rest.RateLimited):
            log.warning("changed files of %s unavailable", app.id, exc_info=True)

            return None, "the code host did not answer which files changed"

        if files is None:
            return None, "the code host could not list every file that changed"

        return files, ""

    def _goal(
        self,
        app: App,
        spec: TargetSpec,
        stage: str | None,
        current: Shipped | None,
        goal: Shipped | None,
        latest: Deployment | None,
    ) -> list[str]:
        scope = f"scope `{stage}`" if stage else "its scope"

        if current is None:
            return [
                f"No successful deployment of `{spec.name}` in {scope} is recorded, so there is no running release to roll back from. Stop here and tell the user; `list_deployments` with `sync=true` refreshes the records if a pipeline shipped something the platform has not seen yet.",
            ]

        if goal is None:
            return [
                f"`{spec.name}` in {scope} runs `{current.tag}` and no earlier successful release of it is recorded: there is nothing to roll back to. Stop here and tell the user.",
            ]

        out = [
            f"Put `{goal.tag}` back on deploy target `{spec.name}` in {scope} of app `{app.name}`, replacing `{current.tag}`, the release it runs now.",
            "",
            "A rollback here is a deploy of an earlier release that already exists: no code change, no new tag, no branch. Check the facts and risks below, show the user the plan and the dry run, and deploy only after an explicit yes.",
        ]

        if latest is not None and latest.status not in SHIPPED:
            out.append("")
            out.append(
                f"The newest attempt on this target, `{latest.version}`, is `{latest.status}`; the running release is the last one that succeeded."
            )

        return out

    @staticmethod
    def _context() -> list[str]:
        return [
            "Action Platform manages apps (repositories) that ship releases (git tags) to deploy targets, each serving one or more scopes (environments such as dev, staging, prod). Every delivery to a target is recorded as a deployment, whoever executed it: the platform's worker, a CI pipeline the platform dispatches or observes, or a person. This brief is generated from those records.",
            "",
            "- `verified`: the platform found the version at the destination. `success`: the executor reported success, not yet confirmed there.",
            "- The hosted platform has no rollback command: going back is `deploy` with the earlier release's tag as `version`, which refuses a release whose readiness for the scope is blocked.",
            "- A deploy to a scope ships every platform-run target serving that scope, not one target alone.",
        ]

    @staticmethod
    def _target(
        app: App,
        spec: TargetSpec,
        stage: str | None,
        url: str,
        criticality: str | None,
        others: list[str],
    ) -> list[str]:
        runner = spec.run_by + (
            f" (workflow `{spec.workflow}`)"
            if spec.workflow
            else f" (job `{spec.job}`)"
            if spec.job
            else ""
        )
        out = [
            f"- App: `{app.name}`, id `{app.registry_id}` (the `id` the platform's tools take).",
            f"- Repository: {url or 'ask the platform for the URL'}.",
            f"- Target: `{spec.name}`, kind `{spec.kind}`, run by {runner}.",
            f"- Scope: `{stage}`"
            + (f", criticality `{criticality}`." if criticality else ".")
            if stage
            else "- Scope: none recorded on these deployments; name one from `list_scopes` before deploying.",
        ]

        if spec.component:
            out.append(
                f"- Component: `{spec.component}` (its tags are `{spec.component}/v<version>`)."
            )

        if others:
            out.append(
                "- Other targets the same deploy ships: "
                + ", ".join(f"`{n}`" for n in others)
                + "."
            )

        return out

    @staticmethod
    def _running(current: Shipped | None, latest: Deployment | None) -> list[str]:
        out: list[str] = []

        if current is None:
            out.append("- Nothing successful recorded.")
        else:
            row = current.row
            out.append(
                f"- `{current.tag}`: `{row.status}`, {day(_when(row))}, by {row.actor or row.executor} through {row.executor}."
            )

            if row.sha:
                out.append(f"- Commit: `{row.sha}`.")

            if row.url:
                out.append(f"- At: {row.url}")

        if latest is not None and latest.status not in SHIPPED:
            out.append(
                f"- Newest attempt: `{latest.version}`, `{latest.status}`, {day(_when(latest))}."
            )

            if latest.error:
                out += [
                    "",
                    "Its error (secrets masked):",
                    "",
                    *fence(compact(redact(latest.error), 600)),
                ]

        return out

    @staticmethod
    def _earlier_lines(earlier: list[Shipped]) -> list[str]:
        if not earlier:
            return ["None recorded."]

        out = ["| Release | Status | When | Executor | |", "|---|---|---|---|---|"]

        for n, one in enumerate(earlier):
            mark = "rollback target" if n == 0 else ""
            out.append(
                f"| `{one.tag}` | {one.row.status} | {day(_when(one.row))} | {one.row.executor} | {mark} |"
            )

        return out

    @staticmethod
    def _undone_lines(undone: list[Release], goal: Shipped | None) -> list[str]:
        if goal is None or not undone:
            return []

        out = [
            f"Going back to `{goal.tag}` takes away {plural(len(undone), 'release')}: "
            + ", ".join(f"`{r.tag}`" for r in undone)
            + ".",
            "",
        ]

        for r in undone:
            body = (r.body or "").strip()

            if body:
                lines = [ln for ln in body.splitlines() if ln.strip()][:NOTE_LINES]
                out += [
                    f"### {r.tag}",
                    "",
                    *(compact(redact(ln), 200) for ln in lines),
                    "",
                ]

        return out

    @staticmethod
    def _migration_lines(
        found: Migrations, goal: Shipped | None, current: Shipped | None
    ) -> list[str]:
        if goal is None or current is None:
            return []

        out: list[str] = []

        if found.files is not None:
            if found.files:
                out.append(
                    f"The code host lists {plural(len(found.files), 'migration file')} changed between `{goal.tag}` and `{current.tag}`:"
                )
                out.append("")
                out += [f"- `{p}`" for p in found.files[:SHOWN_FILES]]

                if len(found.files) > SHOWN_FILES:
                    out.append(f"- … and {len(found.files) - SHOWN_FILES} more")
            else:
                out.append(
                    f"The code host lists no file under a migrations directory (`alembic/versions`, `migrations`, `migration`, `db/migrate`) changed between `{goal.tag}` and `{current.tag}`. A migration kept elsewhere is not seen."
                )
        else:
            out.append(f"Not detectable from the platform's data: {found.why}.")

        if found.notes:
            out += ["", "Release notes that mention the database:", ""]
            out += [f"- `{tag}`: {line}" for tag, line in found.notes]

        out += [
            "",
            "Check it yourself in a clone of the repository before deploying:",
            "",
            *fence(
                f"git fetch --tags\ngit diff --name-status {goal.tag} {current.tag} -- {CHECK_PATHS}",
                "sh",
            ),
        ]

        return out

    @staticmethod
    def _risks(
        spec: TargetSpec,
        stage: str | None,
        current: Shipped | None,
        goal: Shipped | None,
        latest: Deployment | None,
        found: Migrations,
        others: list[str],
        criticality: str | None,
    ) -> list[str]:
        if current is None or goal is None:
            return []

        out: list[str] = []

        if found.files:
            out.append(
                f"- Schema ahead of the code: `{current.tag}` added or changed migrations. `{goal.tag}` will run against the schema they left unless they are reverted; if they are not backward compatible it fails at runtime. Reverting them (a downgrade) can lose data: never run one without a backup and the user's explicit yes."
            )
        elif found.files is None:
            out.append(
                "- Migrations unknown: the platform could not tell whether the schema changed. Run the check above before deploying; if it lists files, treat them as the risk above."
            )

        if found.notes:
            out.append(
                "- The release notes of what the rollback undoes mention the database; read them before deploying."
            )

        if latest is not None and latest.status in ("running", "queued"):
            out.append(
                f"- A deploy of `{latest.version}` is still `{latest.status}` on this target: wait for it to end (`job_status`) before starting another."
            )

        if goal.row.status != "verified":
            out.append(
                f"- `{goal.tag}` was reported successful but never verified at the destination."
            )

        if criticality in STRICT and (
            (goal.release is not None and goal.release.prerelease)
            or "-" in goal.row.version
        ):
            out.append(
                f"- `{goal.tag}` is a pre-release and scope `{stage}` is `{criticality}`: it takes stable and hotfix releases only, so the deploy will refuse it. Pick an earlier stable release from the table."
            )

        if others:
            out.append(
                "- The deploy also ships "
                + ", ".join(f"`{n}`" for n in others)
                + f" at `{goal.tag}`: they go back too."
            )

        if spec.observed:
            out.append(
                f"- `{spec.name}` is run by {spec.run_by}, which the platform does not start: a platform deploy does not move it."
            )

        if not stage:
            out.append(
                "- No scope is recorded on these deployments; `deploy` without `stage` picks one from the branch. Always pass it."
            )

        return out

    def _steps(
        self,
        brief: Brief,
        app: App,
        spec: TargetSpec,
        stage: str | None,
        goal: Shipped,
        current: Shipped,
    ) -> None:
        id = app.registry_id
        scope = f"`stage={stage}`" if stage else "`stage=<scope from list_scopes>`"
        steps: list[tuple[str, str]] = [
            (
                "list_deployments",
                f"`id={id}`, `sync=true`: confirm `{spec.name}` still runs `{current.tag}` and nothing newer arrived.",
            ),
            ("app_releases", f"`id={id}`: confirm the tag `{goal.tag}` exists."),
        ]

        if spec.observed:
            steps += [
                (
                    "run_ci",
                    f"`id={id}`, `ref={goal.tag}`: only when the app's linked pipeline is the one that ships `{spec.name}` from a tag; otherwise the user re-runs that {spec.run_by} pipeline for `{goal.tag}` outside the platform. Ask first.",
                ),
                (
                    "record_deployment",
                    f"`id={id}`, `target={spec.name}`, `version={goal.tag}`"
                    + (f", `stage={stage}`" if stage else "")
                    + ": only for a delivery made by hand; a pipeline the platform observes is recorded by the next sync.",
                ),
            ]
        else:
            steps += [
                (
                    "release_readiness",
                    f"`id={id}`, `tag={goal.tag}`"
                    + (f", `scope={stage}`" if stage else "")
                    + ": the verdict must be `ok`. A `blocked` one names the check to fix; no row means it was never checked.",
                ),
                (
                    "recheck_readiness",
                    f"`id={id}`, `tag={goal.tag}`"
                    + (f", `scope={stage}`" if stage else "")
                    + ": only when there is no row; follow the job with `job_status`, then read `release_readiness` again.",
                ),
                (
                    "deploy",
                    f"`id={id}`, {scope}, `version={goal.tag}`, `dry_run=true`: the preflight. Show its result to the user and wait for an explicit yes.",
                ),
                (
                    "deploy",
                    "the same call with `dry_run=false`, `background=true`.",
                ),
                ("job_status", "the job id it answers, until `done` or `failed`."),
                ("job_logs", "the same job, when it failed or to show progress."),
            ]

        steps += [
            (
                "diagnose",
                f"`id={id}`"
                + (f", `stage={stage}`" if stage else "")
                + ": health, status and URL of what runs now.",
            ),
            (
                "list_deployments",
                f"`id={id}`, `sync=true`: `{spec.name}` shows `{goal.row.version}` as `verified` or `success`.",
            ),
        ]
        brief.platform(steps, heading="Steps through the platform (in order)")

    @staticmethod
    def _rules() -> list[str]:
        return [
            "- Deploy an existing release only. Do not change code, create or move a tag, or push anything to roll back.",
            "- Never run a database downgrade, drop or restore without a fresh backup and the user's explicit yes for that exact command.",
            "- When a tool refuses, report its reason and stop; do not look for another way around the permission or the readiness check.",
            "- If rolling back is unsafe (a migration the earlier release cannot run with), say so and propose a fix-forward release instead of deploying.",
            "- Never print, log or commit secrets, tokens or `.env` values.",
        ]

    @staticmethod
    def _verify(
        brief: Brief,
        app: App,
        spec: TargetSpec,
        stage: str | None,
        goal: Shipped | None,
    ) -> None:
        if goal is None:
            return

        brief.verification(
            f"- `list_deployments` (`sync=true`) shows `{spec.name}`"
            + (f" in `{stage}`" if stage else "")
            + f" at `{goal.row.version}`, `verified` once the platform finds it at the destination.",
            "- `diagnose` reports the target healthy, at the URL it served before.",
            "- The app answers as it did on the earlier release; any migration question above is settled.",
        )
        brief.checklist(
            "Facts confirmed with `list_deployments` before acting",
            "Migrations checked; no downgrade run without a backup and an explicit yes",
            "Readiness `ok` for the scope",
            "Dry run shown to the user and approved",
            "Deploy finished and the target verified",
            "Nothing committed, tagged or pushed",
        )
