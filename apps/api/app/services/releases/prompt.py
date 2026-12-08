"""The readiness prompt: a release's failed checks for a stage as one self-contained Markdown brief any coding agent can follow."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from action_platform.core.ai.masking import redact
from action_platform.core.flow import gitflow
from app.core.db.models import App, Project
from app.services.briefs import Brief, compact, day, plural, repo_of

DETAIL = 600
REPO_IDS = ("manifest.", "lockfile.", "deploy.targets")


def _blocking(check: dict[str, Any]) -> bool:
    return not check.get("ok") and check.get("severity", "error") == "error"


def _failed(check: dict[str, Any]) -> bool:
    return not check.get("ok")


def _needs_code(check: dict[str, Any]) -> bool:
    return str(check.get("id", "")).startswith(REPO_IDS)


class ReadinessPrompt:
    def __init__(self, db: Any) -> None:
        self.db = db
        self.rules = gitflow.current()
        self.tools: set[str] = set()

    def build(
        self,
        project: Project,
        app: App,
        tag: str,
        rows: Sequence[dict[str, Any]],
        stage: str | None = None,
    ) -> str:
        if stage is not None:
            rows = [r for r in rows if r["stage"] == stage]

        stages = [stage] if stage else [r["stage"] for r in rows]
        failing = [r for r in rows if any(_failed(c) for c in r["checks"])]
        pending = [r for r in rows if r["verdict"] == "pending"]
        repo = repo_of(self.db, app, self.rules)
        brief = Brief(
            f"Unblock release {tag} of {app.name} for {', '.join(stages) or 'its scopes'}",
            self.rules,
        )
        brief.goal(*self._goal(app, tag, stage, rows, failing, pending))
        brief.context(*self._context(project, app, tag, repo.url, repo.base))

        for row in failing:
            brief.facts(f"Stage `{row['stage']}`: {row['verdict']}", self._checks(row))

        if stage and not rows:
            brief.facts(
                f"Stage `{stage}`: never checked",
                [
                    f"No readiness result is stored for `{stage}`. Queue one with {brief.tool('releases_recheck')} (`scope` `{stage}`) and follow it as described below."
                ],
            )

        ids = [str(c.get("id", "")) for r in failing for c in r["checks"] if _failed(c)]
        brief.section("What each fix needs", self._kinds(ids))
        brief.platform(
            self._steps(ids), heading="Applying the fixes through the platform"
        )

        if any(_needs_code(c) for r in failing for c in r["checks"] if _failed(c)):
            self._rules(brief, app, repo.base)

        self._verify(brief, tag, stages)
        self._checklist(brief)
        self.tools = brief.tools

        return brief.markdown()

    def _goal(
        self,
        app: App,
        tag: str,
        stage: str | None,
        rows: Sequence[dict[str, Any]],
        failing: list[dict[str, Any]],
        pending: list[dict[str, Any]],
    ) -> list[str]:
        blocking = sum(1 for r in failing for c in r["checks"] if _blocking(c))
        warnings = sum(
            1 for r in failing for c in r["checks"] if _failed(c) and not _blocking(c)
        )
        scope = f"stage `{stage}`" if stage else "every stage that failed a check"

        if not failing:
            lead = (
                "Nothing to fix for this release: stop here."
                if rows and not pending
                else "There is no finished readiness result to fix yet: stop here and re-run this prompt once the check ends."
            )

            return [lead, "", f"Release `{tag}` of `{app.name}`, {scope}."]

        return [
            f"Make release `{tag}` of `{app.name}` deployable: fix {plural(blocking, 'blocking check')} and look at {plural(warnings, 'warning')} on {scope}.",
            "",
            "A blocking check (severity `error`) makes the platform refuse a deploy of this release to the stage. A warning does not block, but is listed so you can decide.",
        ]

    def _context(
        self, project: Project, app: App, tag: str, url: str, base: str
    ) -> list[str]:
        return [
            "Action Platform manages a project made of apps (repositories), each with releases and deployments to scopes (environments such as dev, staging, prod). Before a release reaches a scope the platform runs readiness checks on the files at the release tag and on the destination: configuration, manifests, credentials, permissions and the target's state. Nothing is built or changed by a check. This brief is generated from the stored result of those checks on the Releases screen.",
            "",
            f"- Project: `{project.name}`. App: `{app.name}`. Release: `{tag}`.",
            f"- Repository: {url or 'unknown'}. Integration branch: `{base}`.",
            "- A release is a tag: files inside it never change. A fix in the repository only reaches the stage in a new release cut after the fix is merged.",
        ]

    def _checks(self, row: dict[str, Any]) -> list[str]:
        failed = [c for c in row["checks"] if _failed(c)]
        blocking = [c for c in failed if _blocking(c)]
        warnings = [c for c in failed if not _blocking(c)]
        lines = [f"Last checked: {day(row.get('checked_at'))}.", ""]

        for heading, group in (
            ("Blocking checks", blocking),
            ("Warnings (do not block the deploy)", warnings),
        ):
            if not group:
                continue

            lines += [f"**{heading}**", ""]

            for check in group:
                lines += self._check(check)

            lines.append("")

        return lines

    def _check(self, check: dict[str, Any]) -> list[str]:
        where = [check.get("level") or "target"]

        if check.get("target"):
            where.append(f"target `{check['target']}`")

        fix = check.get("fix")
        detail = compact(redact(str(check.get("detail") or "")), DETAIL)

        return [
            f"- `{check.get('id')}` ({', '.join(where)}): {detail or 'no detail'}",
            f"  - Fix the check reports: {compact(redact(str(fix)), DETAIL)}"
            if fix
            else "  - The check reports no fix: work it out from the detail; do not guess.",
        ]

    def _steps(self, ids: list[str]) -> list[tuple[str, str]]:
        steps = [
            (
                "apps_sync",
                "fetch the platform's clone of the app so the files you read are current.",
            )
        ]

        if any(i == "deploy.stage" for i in ids):
            steps += [
                (
                    "scopes_list",
                    "the scopes the app has; the stage must be one of them.",
                ),
                (
                    "scopes_create",
                    "create the missing scope (show the user what will exist first).",
                ),
            ]

        if any(i == "deploy.targets" or i.startswith("target.") for i in ids):
            steps += [
                ("apps_manifest", "the app's `platform.toml` as text."),
                (
                    "apps_configure",
                    "replace `platform.toml` in the clone, then commit it with `branches_commit` on a git-flow branch.",
                ),
            ]

        if any(i.startswith(("release.tag", "manifest.", "lockfile.")) for i in ids):
            steps += [
                (
                    "releases_list",
                    "the releases known from tags; check the version you are about to supersede.",
                ),
                (
                    "releases_create",
                    "cut the new release from the integration branch once the fix is merged (a dry run until called again with `dry_run=false`).",
                ),
            ]

        if any(_needs_code({"id": i}) for i in ids):
            steps += [
                ("branches_start", "start the git-flow branch for the change."),
                ("branches_commit", "commit the change and open its pull request."),
            ]

        steps += [
            (
                "releases_recheck",
                "queue the check again once the fix is in place; it answers job ids.",
            ),
            ("job_status", "follow a job id until it ends."),
            ("job_logs", "the log of a job."),
            (
                "releases_readiness",
                "the stored verdict per stage and the checks with their fix.",
            ),
        ]

        return steps

    def _kinds(self, ids: list[str]) -> list[str]:
        out: list[str] = []

        if "deploy.stage" in ids:
            out.append(
                "- `deploy.stage`: the stage is not a scope of the app. Create the scope, or deploy to a scope that exists."
            )

        if "release.tag" in ids:
            out.append(
                "- `release.tag`: the release has no usable tag. Cut a release the platform names `v1.2.3` or `<component>/v1.2.3`."
            )

        if any(i.startswith("manifest.") for i in ids):
            out.append(
                "- `manifest.*`: the version a manifest file declares differs from the release. Fix the file on a branch, merge it, then cut a new release; the old tag cannot change."
            )

        if any(i.startswith("lockfile.") for i in ids):
            out.append(
                "- `lockfile.*`: a manifest has no lockfile beside it. Generate it with the package manager, commit it and merge it, then cut a new release."
            )

        if "deploy.targets" in ids:
            out.append(
                "- `deploy.targets`: the app declares no target for the stage. Declare one under `[deploy]` in `platform.toml`."
            )

        if any(i.startswith("target.") or i == "target.readiness" for i in ids):
            out.append(
                "- `target.*`: the deploy target's own checks (credentials, permissions, the destination's state). Use the fix each check reports; a change to `platform.toml` goes through the manifest tools below, and a credential or permission that lives on the code host or the cloud account is changed there, by a person with access: no platform tool sets it."
            )

        known = ("deploy.stage", "release.tag", "deploy.targets")
        other = [
            i
            for i in ids
            if i not in known
            and not i.startswith(("manifest.", "lockfile.", "target."))
        ]

        if other:
            out.append(
                f"- {', '.join(f'`{i}`' for i in dict.fromkeys(other))}: provided by the deploy target's plugin. Follow the fix each one reports; where one reports none, read its detail."
            )

        return out

    def _rules(self, brief: Brief, app: App, base: str) -> None:
        brief.gitflow(
            issue=f"One issue on the repository of `{app.name}` (or reference the platform issue if one exists). One branch and one pull request per concern.",
            kinds=("bugfix", "chore"),
            purpose="the fix",
            example="bugfix/123-release-manifest-version",
            base=f"Base branch of your branch and of the PR: `{base}`.",
            commit="A readiness fix uses `fix(release): set the manifest version to 1.2.3`",
            pr="Open the PR against the base branch, name the readiness check ids it fixes in its description, and wait for CI to be green.",
        )

    def _verify(self, brief: Brief, tag: str, stages: list[str]) -> None:
        scope = f"; `scope` `{stages[0]}`" if len(stages) == 1 else ""
        brief.verification(
            f"- A fix inside the repository only counts in a new release: after the merge cut one with {brief.tool('releases_create')}, then check that release, not `{tag}`.",
            f"- Queue the check again with {brief.tool('releases_recheck')} (`tag`: the release to check{scope}); it answers job ids. Follow each with {brief.tool('job_status')} until it ends ({brief.tool('job_logs')} shows its log). In the web app, Re-check on the release's Timeline & readiness does the same.",
            f"- Read the result with {brief.tool('releases_readiness')}: the stage's verdict must be `ok`, and no blocking check failed.",
            "- A check that still fails names a different cause than before: report it instead of repeating the same change.",
        )

    def _checklist(self, brief: Brief) -> None:
        brief.checklist(
            "Every blocking check listed above fixed, or reported with its reason.",
            "Warnings fixed or consciously left.",
            "Repository changes on a `<kind>/<issue>-<slug>` branch, Conventional Commits, no attribution lines, no secrets.",
            "A new release cut when the fix lives in the repository.",
            "Readiness re-checked and the verdict `ok` for the stage.",
        )
