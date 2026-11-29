"""The adoption suggestion as an AI task: the app's files at the head of its branch and the catalog this installation accepts; the answer pre-fills the install settings a person reviews."""

from __future__ import annotations

from action_platform.core import module, project_types
from action_platform.core.ai.tasks import AdoptionCatalog, AdoptionSource, AdoptionTask
from action_platform.core.scaffold.installer import CI_FILES, WORKFLOWS
from action_platform.core.scaffold.language import EXTENSIONS, MARKERS
from action_platform.providers.deploy import BUILTIN_DEPLOY_TARGETS
from app.services.ai import AiSource, TaskSpec, register_task

TASK = AdoptionTask.name
PERMISSION = "project.manage"


def catalog() -> AdoptionCatalog:
    languages = {language for _, language in MARKERS} | set(EXTENSIONS.values())

    return AdoptionCatalog(
        types=tuple(t for t in project_types.PROJECT_TYPES if t != "empty"),
        languages=tuple(sorted(languages)),
        ci=tuple(CI_FILES),
        deploy_targets=tuple(
            dict.fromkeys([*BUILTIN_DEPLOY_TARGETS, *module.load_deploy_targets()])
        ),
        checks=tuple(w.rsplit(".", 1)[0] for w in WORKFLOWS),
    )


def source_of(source: AiSource) -> AdoptionSource:
    return AdoptionSource(source.files, source.app.name, catalog())


SPEC = register_task(
    TaskSpec(name=TASK, permission=PERMISSION, build=AdoptionTask, source=source_of)
)
