"""Generate projects from leaves, overlay clouds and services on them, push the result: the steps in order, rendering, platform.toml and git each done by its own class."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

from action_platform.core.config import target_defaults
from action_platform.core.exception import TemplateError
from action_platform.core.files import LAST_VERSION_FILE
from action_platform.core.flow.local.repository import Repository
from action_platform.core.flow.workflow import slugify
from action_platform.core.manifest import Manifest
from action_platform.core.scaffold.catalog import Cloud, Leaf, Service
from action_platform.core.scaffold.publisher import SourceCredentialsLike, push_project
from action_platform.core.scaffold.renderer import TemplateRenderer, check_tree
from action_platform.core.wiring import slot, wired

APP_OWNED = frozenset({"Dockerfile", ".dockerignore"})


def generate_project(
    repo: Path,
    leaf: Leaf,
    name: str,
    ci: str | None,
    output: Path,
    extra: dict | None = None,
) -> Path:
    """Render `leaf` into `output`/<slug>. `extra` overrides cookiecutter defaults (description, package_name, github_owner, author, license, source_host…); with an owner, [source_host] names `<owner>/<slug>` on `source_host`."""
    context = {**(extra or {}), "project_name": name}

    if ci is not None:
        context["ci"] = ci

    if leaf.plain:
        return _copy_repository(repo, leaf, name, ci, output, context)

    project = TemplateRenderer().render(repo, leaf.directory, output, context)
    owner = context.get("github_owner")
    manifest = Manifest.of(project)

    if owner and manifest.exists:
        manifest.set_source_host(
            str(context.get("source_host") or "github"), f"{owner}/{project.name}"
        )

    return project


def _copy_repository(
    repo: Path, leaf: Leaf, name: str, ci: str | None, output: Path, context: dict
) -> Path:
    """Copy a plain repository as the new project and make sure it carries platform.toml, hooks and CI."""
    slug = slugify(name)
    target = output / slug

    if target.exists():
        raise TemplateError(f"{target} already exists")

    check_tree(repo)
    shutil.copytree(repo, target, ignore=shutil.ignore_patterns(".git"))
    manifest = Manifest.of(target)

    if not (target / LAST_VERSION_FILE).exists():
        (target / LAST_VERSION_FILE).write_text("0.0.0\n", encoding="utf-8")

    if manifest.exists:
        manifest.rename(slug)
        _set_owner(manifest, context, slug)
        return target

    Repository.init(target, branch="main")

    if leaf.stack:
        wired.installer(target, type_=leaf.type, language=leaf.stack, ci=ci).apply()
    else:
        manifest.path.write_text(
            f'[project]\nname = "{slug}"\ntype = "{leaf.type}"\nci = "{ci or "github"}"\n'
            '\n[release]\nstrategy = "semver"\nchangelog = "conventional"\n',
            encoding="utf-8",
        )
        (target / LAST_VERSION_FILE).write_text("0.0.0\n", encoding="utf-8")

    shutil.rmtree(target / ".git", ignore_errors=True)
    _set_owner(manifest, context, slug)

    if context.get("description"):
        manifest.set_description(str(context["description"]))

    return target


def _set_owner(manifest: Manifest, context: dict, slug: str) -> None:
    """Point [source_host] at the owner, or add it on the chosen host when the copied repository had none."""
    owner = context.get("github_owner")

    if not owner or not manifest.exists:
        return

    if "[source_host]" in manifest.text():
        manifest.set_owner(owner)
    else:
        manifest.set_source_host(
            str(context.get("source_host") or "github"), f"{owner}/{slug}"
        )


def require_ci_choice(spec: Path, meta: dict) -> None:
    """Refuse an overlay whose `ci` choice the project's `[project] ci` is not one of, naming apps_configure as the way to set it."""
    try:
        choices = json.loads(spec.read_text(encoding="utf-8")).get("ci")
    except (OSError, ValueError):
        return

    ci = meta.get("ci", "github")

    if isinstance(choices, list) and ci not in choices:
        raise TemplateError(
            f'[project] ci is "{ci}" but the overlay supports {", ".join(choices)}: '
            "set it first with apps_configure (ci = ...), then apply the cloud again"
        )


def apply_cloud(repo: Path, cloud: Cloud, project: Path, record: bool = True) -> Path:
    """Overlay `cloud` onto an existing project directory and, unless `record` is off, record it as its deploy target in platform.toml, with what the target kind sets for this project (an image, the workflow that publishes it)."""
    meta = Manifest.of(project).project
    type_ = meta.get("type", "")
    language = meta.get("language", "")
    template = "/".join(
        str(meta.get(key) or "") for key in ("type", "stack", "template")
    )
    reason = cloud.excluded(template)

    if reason is not None:
        raise TemplateError(f"cloud {cloud.name} does not support {template}: {reason}")

    if not cloud.supports(
        type_, language, has_dockerfile=(project / "Dockerfile").is_file()
    ):
        hint = (
            "; add a Dockerfile to the app to deploy any other language"
            if cloud.dockerfile
            else ""
        )

        raise TemplateError(
            f"cloud {cloud.name} does not support {type_}/{language} "
            f"(types: {cloud.types or 'any'}, languages: {cloud.languages or 'any'}){hint}"
        )

    root = cloud.root or repo
    renderer = TemplateRenderer()

    if (root / cloud.directory / "cookiecutter.json").exists():
        require_ci_choice(root / cloud.directory / "cookiecutter.json", meta)
        renderer.overlay(
            root,
            cloud.directory,
            project,
            {
                "project_name": meta.get("name", project.name),
                "github_owner": meta.get("github_owner", ""),
                "language": language,
                "type": type_,
                "ci": meta.get("ci", "github"),
                "runtime": meta.get("runtime", ""),
            },
            keep=APP_OWNED,
        )
    else:
        renderer.copy(root / cloud.directory, project, keep=APP_OWNED)

    if record:
        manifest = Manifest.of(project)
        manifest.set_deploy_target(
            cloud.name, target_defaults(cloud.name, manifest.data())
        )

    return project


def apply_service(
    repo: Path, service: Service, project: Path, provider: str | None = None
) -> Path:
    """Add `services/<name>/` to the project and record it under [services] in platform.toml."""
    meta = Manifest.of(project).project
    provider = provider or (service.providers[0] if service.providers else "")

    if service.providers and provider not in service.providers:
        raise TemplateError(
            f"service {service.name} has no provider {provider!r} "
            f"(available: {', '.join(service.providers)})"
        )

    existing = project / "services" / service.name
    if existing.exists():
        shutil.rmtree(existing)

    TemplateRenderer().overlay(
        repo,
        service.directory,
        project,
        {
            "project_name": meta.get("name", project.name),
            "github_owner": meta.get("github_owner", ""),
            "provider": provider,
        },
    )

    Manifest.of(project).set_service(service.name, provider)

    return project


@slot("scaffolder")
class Scaffolder:
    """Generating a project, overlaying a cloud, adding a service, pushing the result — the module's functions as one replaceable class."""

    def generate(
        self,
        repo: Path,
        leaf: Leaf,
        name: str,
        ci: str | None,
        output: Path,
        extra: dict | None = None,
    ) -> Path:
        return generate_project(repo, leaf, name, ci, output, extra)

    def apply_cloud(
        self, repo: Path, cloud: Cloud, project: Path, record: bool = True
    ) -> Path:
        return apply_cloud(repo, cloud, project, record)

    def apply_service(
        self, repo: Path, service: Service, project: Path, provider: str | None = None
    ) -> Path:
        return apply_service(repo, service, project, provider)

    def push(
        self,
        project: Path,
        private: bool = False,
        branch: str = "main",
        credentials: SourceCredentialsLike | None = None,
    ) -> str:
        return push_project(project, private, branch, credentials)
