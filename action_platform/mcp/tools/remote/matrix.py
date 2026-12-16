"""What the platform can generate: project types, stacks, templates, clouds and services."""

from __future__ import annotations

from typing import Annotated, Any

from pydantic import Field

from action_platform.core.operations import operation
from action_platform.mcp import schemas
from action_platform.mcp.annotations import READ_ONLY, tool
from action_platform.remote.client import Remote


def register(mcp: Any, remote: Remote) -> None:
    @tool(
        mcp,
        operation("templates", "list"),
        annotations=READ_ONLY,
    )
    def list_matrix() -> schemas.Matrix:
        """Project types, stacks, templates, clouds and services the platform can generate.

        Merges the official repository with every template repository the
        organization added; each entry carries its `source`, and `sources`
        lists them with their status. Pass a custom source's name to
        apps_init, apps_cloud and services_add.
        """
        return remote.matrix()

    @tool(
        mcp,
        operation("templates", "prompt"),
        annotations=READ_ONLY,
    )
    def template_prompt(
        type: Annotated[str, Field(description="Project type from templates_list")],
        template: Annotated[
            str, Field(description="Template name from templates_list")
        ],
        stack: Annotated[
            str, Field(description="Stack of the template; empty when it has none")
        ] = "",
    ) -> str:
        """The Markdown brief that makes any coding agent create an app from one template and take its first release to a scope: what the template is and generates (from the catalog's metadata), the options of apps_init with defaults and choices, the CI it ships, and the first release and deploy steps through the platform's tools; a deploy is dispatched with `workflow_dispatch`, never started by a release or a tag trigger. Same data as the Templates screen; paste it into any agent terminal or follow it yourself."""
        return remote.template_prompt(type, template, stack)
