"""The template prompt: one template of the catalog as a Markdown brief that creates an app from it and takes its first release to a scope."""

from __future__ import annotations

from typing import Any

from action_platform.core.flow import gitflow
from action_platform.core.scaffold.identity import LICENSES
from action_platform.core.scaffold.installer import CI_FILES
from app.core.errors import NotFound
from app.services.briefs import Brief, compact
from app.services.templates.service import CatalogService

CI_KINDS = ("github", "gitlab", "jenkins", "bitbucket")


class TemplatePrompt:
    def __init__(self, catalog: CatalogService | None = None) -> None:
        self.catalog = catalog or CatalogService()
        self.rules = gitflow.current()
        self.tools: set[str] = set()

    def build(self, type_: str, template: str, stack: str = "") -> str:
        matrix = self.catalog.matrix()
        row = next(
            (
                p
                for p in matrix["projects"]
                if (p["type"], p["stack"], p["template"]) == (type_, stack, template)
            ),
            None,
        )

        if row is None:
            raise NotFound("template not found")

        language = row["language"] or ""
        clouds = [
            c
            for c in matrix["clouds"]
            if (not c["types"] or type_ in c["types"])
            and (not c["languages"] or row["stack"] in c["languages"])
        ]
        brief = Brief(f"Create an app from the {template} template", self.rules)
        brief.goal(
            f"Create a new app from the `{self._id(row)}` template with the {brief.tool('apps_init')} tool of the `action-platform` MCP server, then take its first release to a scope."
        )
        brief.facts("What the template is", self._what(row, matrix, language))
        brief.facts("What it generates", self._generates(row))
        brief.facts("Options", self._options(brief, row, clouds), keep=True)
        brief.facts("The CI it ships", self._ci(brief))
        brief.platform(self._steps(brief, row, clouds), "First release and deploy")
        self._rules(brief)
        brief.verification(
            f"- {brief.tool('apps_get')} shows the new app and its repository; {brief.tool('pipelines_link')} shows the pipeline and, after a run, its result.",
            f"- {brief.tool('releases_readiness')} has no blocked scope for the release before you deploy it.",
            f"- {brief.tool('deployments_list')} shows the release at the scope after the deploy.",
        )
        brief.checklist(
            "Project, code host and options confirmed with the user before `apps_init`.",
            "The generated repository read before relying on any of its files.",
            "CI green on the default branch.",
            "Release cut as a dry run first, then for real after a yes.",
            "Readiness ok for the scope before the deploy; deploy dry run shown before the real one.",
            "Later changes on a git-flow branch with a pull request; no secrets committed.",
        )
        self.tools = brief.tools

        return brief.markdown()

    @staticmethod
    def _id(row: dict[str, Any]) -> str:
        return "/".join(p for p in (row["type"], row["stack"], row["template"]) if p)

    def _what(
        self, row: dict[str, Any], matrix: dict[str, Any], language: str
    ) -> list[str]:
        kind = next((t for t in matrix["types"] if t["id"] == row["type"]), None)
        lines = [f"- Template: `{self._id(row)}`"]

        if row["description"]:
            lines.append(f"- Description: {compact(row['description'])}")

        label = (kind or {}).get("label") or row["type"]
        lines.append(f"- Project type: `{row['type']}` ({label})")

        if kind and kind.get("description"):
            lines.append(f"- What that type means: {compact(kind['description'])}")

        if row["stack"]:
            lines.append(f"- Stack: `{row['stack']}`")

        if language:
            lines.append(f"- Language: `{language}`")

        if row["framework"]:
            lines.append(f"- Framework: {row['framework']}")

        lines.append(f"- Source: `{row['source']}`")

        if row["default"]:
            lines.append(
                f"- It is the default template of {row['type']}/{row['stack']}: `apps_init` without `template` picks it."
                if row["stack"]
                else "- It is the default template of its type."
            )

        return lines

    def _generates(self, row: dict[str, Any]) -> list[str]:
        where = (
            f"the `{row['path']}` directory of the templates repository"
            if row["path"]
            else "the templates repository"
        )
        lines = [
            f"- A new repository on your code host, created and pushed by `apps_init`, rendered from {where}."
        ]

        if row["url"]:
            lines.append(f"- Browse the tree before you commit to it: {row['url']}")

        lines.append(
            "- The platform's `platform.toml` records the repository on its code host and, when you pass `cloud`, the deploy target."
        )
        lines.append(
            "- The catalog lists no file inventory for a template. Read the generated repository (README, `platform.toml`, the pipeline file) before you rely on any file."
        )

        return lines

    def _options(
        self, brief: Brief, row: dict[str, Any], clouds: list[dict[str, Any]]
    ) -> list[str]:
        init = brief.tool("apps_init")
        lines = [
            f"Arguments of {init}. Required ones have no default: ask the user, do not guess.",
            "",
            "Required:",
            f"- `project`: the project that will own the app; {brief.tool('projects_list')} lists them, {brief.tool('projects_create')} makes one.",
            f"- `type`: `{row['type']}` (this template).",
            "- `name`: the app's human name; the slug is derived from it.",
        ]

        if row["stack"]:
            lines.append(f"- `stack`: `{row['stack']}` (this template).")

        lines.append(f"- `template`: `{row['template']}` (this template).")
        lines += [
            "",
            "With defaults:",
            f"- `ci`: default `github`; choices {', '.join(f'`{c}`' for c in CI_KINDS)}. It picks the pipeline and the code host kind (GitHub unless `gitlab` or `bitbucket`).",
            "- `cloud`: default none; the deploy overlay applied on top of the template."
            + (
                f" Compatible with this template: {', '.join(f'`{c["name"]}`' for c in clouds)}."
                if clouds
                else " The catalog lists no cloud overlay for this template."
            ),
            "- `private`: default `true`; `false` makes the repository public, only on the user's word.",
            f"- `license`: default `none`; choices {', '.join(f'`{x}`' for x in LICENSES)}. Ask the user.",
            "- `owner`: the account or organization on the code host that owns the repository; default the host's default owner.",
            f"- `host`: the code host from {brief.tool('list_hosts')}; default the organization's only host, else the one matching `owner` or `ci`.",
        ]

        return lines

    def _ci(self, brief: Brief) -> list[str]:
        lines = [
            "- The `ci` option decides which pipeline the repository gets; the code host kind follows it (GitHub for `github` and `jenkins`, GitLab for `gitlab`, Bitbucket for `bitbucket`).",
            "- Pipeline files the platform's installer writes per kind:",
        ]

        for kind in CI_KINDS:
            files = ", ".join(f"`{f}`" for f in CI_FILES[kind])
            lines.append(f"  - `{kind}`: {files}")

        lines += [
            "- A template may carry its own pipeline: read the generated one to see the real stages.",
            f"- {brief.tool('pipelines_link')} shows which runner the app is linked to and its latest runs; {brief.tool('pipelines_run')} starts it on a branch or tag (ask first).",
        ]

        return lines

    def _steps(
        self, brief: Brief, row: dict[str, Any], clouds: list[dict[str, Any]]
    ) -> list[tuple[str, str]]:
        steps = [
            (
                "organizations_whoami",
                "who you act as and the permissions that result; `apps_init` needs `project.manage`, `releases_create` and `deployments_create` need release rights.",
            ),
            (
                "projects_list",
                f"pick the project; {brief.tool('projects_create')} makes one when none fits.",
            ),
            (
                "list_hosts",
                "the connected code hosts; `apps_init` creates the repository on one of them.",
            ),
            (
                "apps_init",
                "show the user type, stack, template, name, `ci`, `cloud`, `private`, `license`, `owner` and `host`, wait for a yes, then call it; it creates the repository, pushes it and registers the app. The answer carries the app id the other tools take.",
            ),
            ("apps_sync", "bring the clone up to date before you read or change it."),
            (
                "apps_get",
                "the app, its repository and its default branch.",
            ),
            (
                "pipelines_link",
                "the pipeline linked to the app and its first runs; wait for it to pass on the default branch (`sync=true` asks the CI for new runs).",
            ),
            (
                "scopes_list",
                f"where the app's releases can be deployed and each scope's criticality; {brief.tool('scopes_create')} adds one when none exists.",
            ),
            (
                "releases_create",
                "a dry run first: show `next`, `branch` and the changelog. Stable versions come only from main or master. After a yes call it again with `dry_run=false`.",
            ),
            (
                "releases_readiness",
                f"per scope a verdict (ok, blocked, pending) for the new tag; a blocked scope refuses the deploy. {brief.tool('releases_recheck')} queues a new check and {brief.tool('job_status')} follows it.",
            ),
            (
                "deployments_create",
                "dry run first (preflight), show the result, then `dry_run=false` with the scope as `stage` and the release as `version`. A deploy never ships an untagged tree.",
            ),
            (
                "deployments_list",
                f"what arrived at each target; {brief.tool('apps_diagnose')} shows health, status and URL of what is deployed.",
            ),
        ]

        if clouds:
            steps.insert(
                5,
                (
                    "apps_cloud",
                    f"apply a deploy overlay later if you skipped `cloud`; commit the result with {brief.tool('branches_commit')}.",
                ),
            )

        return steps

    def _rules(self, brief: Brief) -> None:
        brief.gitflow(
            issue="Work from an issue on the new repository when you change it after the first push.",
            kinds=("feature", "chore"),
            purpose="the first changes to the generated app",
            example="feature/1-first-endpoint",
            base="Base branch of your branch and of the PR: the integration branch of the new repository.",
            commit="The first change reads `feat(app): add the first endpoint (#1)`",
            pr="Open the PR against the base branch and wait for CI to be green.",
        )
