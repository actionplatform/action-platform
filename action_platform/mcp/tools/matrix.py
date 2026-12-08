"""What can be generated: projects, clouds, services."""

from __future__ import annotations

from typing import Annotated, Any

from pydantic import Field

from action_platform.core.operations import operation
from action_platform.core.scaffold.catalog import load_matrix
from action_platform.mcp import schemas
from action_platform.mcp.annotations import READ_ONLY, tool


def register(mcp: Any) -> None:
    @tool(
        mcp,
        operation("templates", "list"),
        aliases=("list_matrix",),
        annotations=READ_ONLY,
    )
    def list_matrix(
        source: Annotated[
            str | None,
            Field(
                description="Another templates repository as url[@ref]; default is the official actionplatform/templates at v1"
            ),
        ] = None,
    ) -> schemas.Matrix:
        """Projects (type/stack/template), clouds and services available to generate.

        Start here. `types` says what each project type is and the scope
        kind its deploys default to. `default` marks the template `projects_init` picks when
        none is given; a cloud lists the `types` and `languages` it accepts.
        Pass `source` to read a custom templates repository instead of the
        official one; the same value then goes to projects_init, apps_cloud
        and apps_service.
        """
        _, matrix = load_matrix(source=source)

        return {
            "types": [
                {
                    "id": t.id,
                    "label": t.label,
                    "description": t.description,
                    "scope_kind": t.scope_kind,
                }
                for t in matrix.type_infos
            ],
            "projects": [
                {
                    "type": leaf.type,
                    "stack": leaf.stack,
                    "template": leaf.template,
                    "default": leaf.default,
                    "description": leaf.description,
                }
                for leaf in matrix.leaves
            ],
            "clouds": [
                {
                    "name": c.name,
                    "types": c.types,
                    "languages": c.languages,
                    "excludes": c.excludes,
                    "description": c.description,
                }
                for c in matrix.clouds
            ],
            "services": [
                {
                    "name": s.name,
                    "providers": s.providers,
                    "description": s.description,
                }
                for s in matrix.services
            ],
        }
