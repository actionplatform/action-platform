"""Create and shape a project: init, cloud overlay, services, platform.toml."""

from pathlib import Path
from typing import Annotated, Any

from pydantic import Field

from action_platform.core import project_types
from action_platform.core.exception import ActionPlatformError
from action_platform.core.manifest import Manifest
from action_platform.core.operations import operation
from action_platform.core.scaffold import identity, installer as installing
from action_platform.core.scaffold.catalog import (
    Matrix,
    load_matrix,
    with_plugin_clouds,
)
from action_platform.core.scaffold.platform_services import (
    SERVICES as PLATFORM_SERVICES,
    enable_platform_service,
    is_platform_service,
)
from action_platform.core.scaffold.sources import LocalTemplateStore
from action_platform.core.wiring import wired
from action_platform.mcp import schemas
from action_platform.mcp.annotations import REACHES_OUT, READ_ONLY, WRITES_LOCAL, tool
from action_platform.mcp.params import ProjectDir

TemplateSourceArg = Annotated[
    str | None,
    Field(
        description="Templates repository as url[@ref]; default is the official one. Use the same value given to templates_list."
    ),
]


def _root(project: str | None) -> Path:
    return Path(project).resolve() if project else Path.cwd()


def offered() -> Matrix:
    """The matrix this machine already has — the templates directory or the cached clone, never a fetch — with the clouds of the enabled plugins."""
    config = LocalTemplateStore().config
    root = Path(config.dir).expanduser() if config.dir else config.cache

    try:
        matrix = Matrix.from_json(root / "index.json")
    except ActionPlatformError:
        matrix = Matrix()

    return with_plugin_clouds(matrix)


def described(kind: str, names: list[str]) -> str:
    if not names:
        return f"A {kind} from templates_list"

    return f"One of {', '.join(sorted(names))}; templates_list describes each and lists more from a custom `source`"


def register(mcp: Any) -> None:
    matrix = offered()
    Cloud = Annotated[
        str, Field(description=described("cloud", [c.name for c in matrix.clouds]))
    ]
    ServiceName = Annotated[
        str,
        Field(
            description=described(
                "service", [x.name for x in matrix.services] + list(PLATFORM_SERVICES)
            )
        ),
    ]
    providers = sorted({p for x in matrix.services for p in x.providers})

    @tool(
        mcp,
        operation("projects", "init"),
        annotations=WRITES_LOCAL,
    )
    def init_project(
        type: Annotated[
            str, Field(description=described("project type", matrix.types()))
        ],
        name: Annotated[str, Field(description="Human name; the slug is derived.")],
        stack: Annotated[
            str | None,
            Field(
                description="Stack of the template, such as python or node; list_matrix shows them"
            ),
        ] = None,
        template: Annotated[
            str | None, Field(description="Template of the stack; omit for the default")
        ] = None,
        ci: Annotated[
            str, Field(description="github, gitlab, jenkins or bitbucket")
        ] = "github",
        cloud: Annotated[
            str | None,
            Field(
                description="Deploy overlay. "
                + described("cloud", [c.name for c in matrix.clouds])
            ),
        ] = None,
        output: Annotated[
            str | None, Field(description="Parent directory; default is the cwd.")
        ] = None,
        source: TemplateSourceArg = None,
        owner: Annotated[
            str | None,
            Field(
                description="Account or organization that owns the repository; default the account the host's credentials on this machine belong to. Ask the user when unsure."
            ),
        ] = None,
        author: Annotated[
            str | None,
            Field(
                description="Author in the manifest and LICENSE; default git config user.name"
            ),
        ] = None,
        license: Annotated[
            str,
            Field(description="mit, apache-2.0 or none (no LICENSE); ask the user"),
        ] = "none",
        host: Annotated[
            str | None,
            Field(
                description="github, gitlab or bitbucket; default gitlab or bitbucket when ci names it, else github"
            ),
        ] = None,
    ) -> schemas.Generated:
        """Generate a project from the templates matrix, optionally with a cloud overlay.

        Nothing leaves the machine: use `projects_push` afterwards to create
        the remote repository. Call `templates_list` first when unsure of the
        type, stack or template names. Owner, author and licence are the
        user's: the answer says which owner was used, empty when none was
        found — projects_push refuses until there is one.

        A deploy starts only when the platform dispatches the target's workflow (`workflow_dispatch`, inputs `version` and `registry`) on an existing release tag; a workflow triggered by `release: published` or `push: tags` starts a deploy by creating a release and breaks the rule.
        """
        repo, matrix = load_matrix(source=source)
        leaf = matrix.resolve(type, stack, template)
        host = host or identity.host_for(ci)
        identity.check(license, host)
        owner = owner or identity.account(host)
        extra = {
            "author": identity.git_author() if author is None else author,
            "license": license,
            "source_host": host,
        }

        if owner:
            extra["github_owner"] = owner

        project = wired.scaffolder().generate(
            repo, leaf, name=name, ci=ci, output=_root(output), extra=extra
        )
        result = {
            "path": str(project),
            "template": leaf.directory,
            "owner": owner,
            "author": extra["author"],
            "license": license,
        }

        if cloud:
            wired.scaffolder().apply_cloud(repo, matrix.cloud(cloud), project)
            result["cloud"] = cloud

        return result

    @tool(
        mcp,
        operation("projects", "push"),
        annotations=REACHES_OUT,
    )
    def push(
        project: ProjectDir = None,
        private: Annotated[
            bool,
            Field(
                description="false makes the repository public; only on the user's word"
            ),
        ] = True,
    ) -> schemas.Pushed:
        """Create the remote repository through [source_host] and push the first commit.

        Creates a private repository unless `private` is false. On GitHub an
        existing repository with no commits (made by hand) is adopted: nothing
        is created and the first commit is pushed into it; one with commits is
        refused, so generate under another name or use projects_install.
        Refuses a project whose platform.toml names no owner ([source_host]
        repo). Confirm the owner and the visibility with the user before calling.
        """
        return {"remote": wired.scaffolder().push(_root(project), private=private)}

    @tool(
        mcp,
        operation("apps", "cloud"),
        aliases=("cloud_set",),
        annotations=WRITES_LOCAL,
    )
    def cloud_set(
        cloud: Cloud,
        project: ProjectDir = None,
        source: TemplateSourceArg = None,
    ) -> schemas.CloudSet:
        """Apply a deploy overlay to an existing project and set [deploy] target in platform.toml.

        Replaces the previous target. The overlay refuses a project whose
        type or language it does not support.
        """
        repo, matrix = load_matrix(source=source)
        root = _root(project)
        wired.scaffolder().apply_cloud(repo, matrix.cloud(cloud), root)

        return {"path": str(root), "deploy_target": cloud}

    @tool(
        mcp,
        operation("services", "add"),
        aliases=("apps_service", "service_add"),
        annotations=WRITES_LOCAL,
    )
    def service_add(
        service: ServiceName,
        provider: Annotated[
            str | None,
            Field(
                description=(
                    f"One of the service's providers ({', '.join(providers)})"
                    if providers
                    else "One of the service's providers in templates_list"
                )
                + "; default is the first listed"
            ),
        ] = None,
        project: ProjectDir = None,
        source: TemplateSourceArg = None,
    ) -> schemas.ServiceAdded:
        """Add a dependency as services/<name>/ with `up` (provision) and `link` (env vars) scripts; `secrets`, which the platform runs, is only recorded as `secrets = "platform"` under [services]."""
        root = _root(project)

        if is_platform_service(service):
            return {
                "path": str(root / "platform.toml"),
                "provider": enable_platform_service(root, service, provider),
            }

        repo, matrix = load_matrix(source=source)
        wired.scaffolder().apply_service(
            repo, matrix.service(service), root, provider=provider
        )

        return {"path": str(root / "services" / service), "provider": provider}

    @tool(
        mcp,
        operation("projects", "install"),
        annotations=WRITES_LOCAL,
    )
    def install_platform(
        project: ProjectDir = None,
        type: Annotated[str, Field(description=project_types.names())] = "web",
        language: Annotated[
            str | None,
            Field(
                description="python, go, node, php, java, kotlin, rust, ruby, csharp, elixir, swift, scala, shell, or none for no quality config; default detected from the repo"
            ),
        ] = None,
        ci: Annotated[
            str | None,
            Field(
                description="github, gitlab, jenkins, bitbucket, or none for no pipeline files; default platform.toml, else the CI the repository already has, else the one of its remote"
            ),
        ] = None,
        version: Annotated[
            str | None,
            Field(
                description="LAST_VERSION to start from; default the newest release tag, else the manifest's version, else the newest CHANGELOG entry, else 0.0.0"
            ),
        ] = None,
        dry_run: Annotated[
            bool, Field(description="true only reports what would be created")
        ] = True,
    ) -> schemas.InstallPlan:
        """Install the platform in an existing repository: platform.toml, .code_quality, CI checks, AGENTS.md, and git hooks into .git/hooks.

        Never overwrites a file that exists. Defaults to a dry run — show the
        plan, then call again with dry_run=false. App code and existing deploy
        files are not touched.

        A deploy starts only when the platform dispatches the target's workflow (`workflow_dispatch`, inputs `version` and `registry`) on an existing release tag; a workflow triggered by `release: published` or `push: tags` starts a deploy by creating a release and breaks the rule.
        """
        plan = installing.install(
            _root(project),
            type_=type,
            language=language,
            ci=ci,
            dry_run=dry_run,
            version=version,
        )

        return {
            "path": str(plan.root),
            "language": plan.language,
            "type": plan.type,
            "ci": plan.ci,
            "detected_ci": plan.detected_ci,
            "warnings": plan.warnings,
            "ci_snippet": plan.ci_snippet,
            "seeds": [
                {"file": s.file, "version": s.version, "source": s.source}
                for s in plan.seeds
            ],
            "created": plan.created,
            "kept": plan.skipped,
            "hooks_installed": plan.hooks_installed,
            "hooks_preserved": plan.hooks_preserved,
            "hooks_skipped": plan.hooks_skipped,
            "dry_run": dry_run,
        }

    @tool(
        mcp,
        operation("projects", "get"),
        annotations=READ_ONLY,
    )
    def project_info(project: ProjectDir = None) -> schemas.ProjectInfo:
        """Read platform.toml: name, type, stack, language, deploy target, services."""
        return Manifest.of(_root(project)).project
