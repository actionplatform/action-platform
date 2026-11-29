"""The adoption task: from a repository's existing CI and build files, the settings its install should use and how its pipeline maps onto the platform's checks."""

from __future__ import annotations

import json
from collections.abc import Iterable
from dataclasses import dataclass
from typing import ClassVar, TypeVar

from pydantic import BaseModel

from action_platform.abc.ai import AIInput
from action_platform.abc.repo_view import RepoView
from action_platform.core.ai.evidence import ground
from action_platform.core.ai.task import AITask, Dropped, Validated

CI_FILES = ("Jenkinsfile", ".gitlab-ci.yml", "bitbucket-pipelines.yml")
WORKFLOWS = ".github/workflows"
MAX_WORKFLOWS = 12
MANIFESTS = (
    "platform.toml",
    "package.json",
    "pyproject.toml",
    "requirements.txt",
    "setup.py",
    "pom.xml",
    "build.gradle",
    "build.gradle.kts",
    "go.mod",
    "Cargo.toml",
    "composer.json",
    "Gemfile",
    "Dockerfile",
    "docker-compose.yml",
    "docker-compose.yaml",
    "compose.yml",
    "compose.yaml",
)
README = ("README.md", "README.rst", "README")
README_CHARS = 4000
BUILD_STEPS = ("install", "build", "test", "lint", "package")
MAX_COMMAND = 300
MAX_WHY = 600

Item = TypeVar("Item", bound=BaseModel)


class Suggested(BaseModel):
    value: str
    why: str
    confidence: float
    evidence: list[str]


class DeployTargetSuggestion(BaseModel):
    kind: str
    why: str
    confidence: float
    evidence: list[str]


class BuildCommand(BaseModel):
    step: str
    command: str
    why: str
    evidence: list[str]


class CiJobMapping(BaseModel):
    file: str
    job: str
    platform_check: str
    keep: bool
    why: str
    evidence: list[str]


class AdoptionProposal(BaseModel):
    summary: str
    type: Suggested | None = None
    language: Suggested | None = None
    ci: Suggested | None = None
    deploy_targets: list[DeployTargetSuggestion] = []
    build: list[BuildCommand] = []
    ci_jobs: list[CiJobMapping] = []


@dataclass(frozen=True)
class AdoptionCatalog:
    """The values the platform accepts, as this installation knows them."""

    types: tuple[str, ...]
    languages: tuple[str, ...]
    ci: tuple[str, ...]
    deploy_targets: tuple[str, ...]
    checks: tuple[str, ...]

    def as_dict(self) -> dict[str, list[str]]:
        return {
            "type": list(self.types),
            "language": list(self.languages),
            "ci": list(self.ci),
            "deploy_target_kind": list(self.deploy_targets),
            "build_step": list(BUILD_STEPS),
            "platform_check": [*self.checks, "none"],
        }


@dataclass(frozen=True)
class AdoptionSource:
    files: RepoView
    app: str
    catalog: AdoptionCatalog


def _why(text: str) -> str:
    return " ".join(text.split())[:MAX_WHY]


def _confidence(value: float) -> float:
    return round(min(max(float(value), 0.0), 1.0), 2)


class AdoptionTask(AITask[AdoptionSource, AdoptionProposal]):
    name: ClassVar[str] = "adoption"
    schema: ClassVar[type[BaseModel]] = AdoptionProposal
    prompt_version: ClassVar[str] = "v1"
    max_output: ClassVar[int] = 6000

    def ci_paths(self, view: RepoView) -> list[str]:
        workflows = [p for p in view.list(WORKFLOWS) if p.endswith((".yml", ".yaml"))][
            :MAX_WORKFLOWS
        ]

        return [p for p in CI_FILES if view.exists(p)] + workflows

    def collect(self, source: AdoptionSource) -> list[AIInput]:
        view = source.files
        inputs = [
            AIInput(
                ref="catalog",
                name="catalog",
                kind="catalog",
                content=json.dumps(source.catalog.as_dict(), sort_keys=True),
            ),
            AIInput(
                ref="listing",
                name="listing",
                kind="listing",
                content="\n".join(view.list("")),
            ),
        ]
        readme = self.readme(view)

        for path in self.paths(view):
            found = self.file(view, path)

            if found is None:
                continue

            if path == readme:
                found = AIInput(
                    found.ref, found.name, found.kind, found.content[:README_CHARS]
                )

            inputs.append(found)

        return inputs

    def readme(self, view: RepoView) -> str | None:
        return next((p for p in README if view.exists(p)), None)

    def paths(self, view: RepoView) -> list[str]:
        """Every file the task reads, in the order it sends them: CI first, then the manifests, then the README."""
        readme = self.readme(view)

        return [
            *self.ci_paths(view),
            *(p for p in MANIFESTS if view.exists(p)),
            *([readme] if readme else []),
        ]

    def validate(
        self, out: AdoptionProposal, source: AdoptionSource
    ) -> Validated[AdoptionProposal]:
        catalog = source.catalog
        refs = set(self.paths(source.files)) | {"listing"}
        ci_files = set(self.ci_paths(source.files))
        dropped: list[Dropped] = []

        def one(
            where: str, item: Suggested | None, known: Iterable[str], label: str
        ) -> Suggested | None:
            if item is None:
                return None

            allowed = list(known)

            if item.value not in allowed:
                dropped.append(
                    Dropped(
                        where,
                        f"unknown {label} {item.value!r} (known: {', '.join(allowed)})",
                    )
                )
                return None

            kept = self._grounded([item], refs, where, dropped)

            if not kept:
                return None

            return kept[0].model_copy(
                update={
                    "why": _why(item.why),
                    "confidence": _confidence(item.confidence),
                }
            )

        chosen = {
            "type": one("type", out.type, catalog.types, "type"),
            "language": one(
                "language", out.language, (*catalog.languages, "none"), "language"
            ),
            "ci": one("ci", out.ci, catalog.ci, "CI"),
        }
        deploy: list[DeployTargetSuggestion] = []

        for index, target in enumerate(out.deploy_targets):
            where = f"deploy_targets[{index}]"

            if target.kind not in catalog.deploy_targets:
                dropped.append(
                    Dropped(
                        where,
                        f"unknown deploy target kind {target.kind!r} (known: {', '.join(catalog.deploy_targets)})",
                    )
                )
            elif any(d.kind == target.kind for d in deploy):
                dropped.append(Dropped(where, f"{target.kind} is already proposed"))
            else:
                for kept in self._grounded([target], refs, where, dropped):
                    deploy.append(
                        kept.model_copy(
                            update={
                                "why": _why(kept.why),
                                "confidence": _confidence(kept.confidence),
                            }
                        )
                    )

        build: list[BuildCommand] = []

        for index, command in enumerate(out.build):
            where = f"build[{index}]"
            text = command.command.strip()

            if command.step not in BUILD_STEPS:
                dropped.append(
                    Dropped(
                        where,
                        f"unknown build step {command.step!r} (known: {', '.join(BUILD_STEPS)})",
                    )
                )
            elif not text or "\n" in text or len(text) > MAX_COMMAND:
                dropped.append(
                    Dropped(
                        where,
                        f"a command is one line of at most {MAX_COMMAND} characters",
                    )
                )
            else:
                build += [
                    c.model_copy(update={"command": text, "why": _why(c.why)})
                    for c in self._grounded([command], refs, where, dropped)
                ]

        checks = (*catalog.checks, "none")
        jobs: list[CiJobMapping] = []

        for index, job in enumerate(out.ci_jobs):
            where = f"ci_jobs[{index}]"

            if job.file not in ci_files:
                dropped.append(
                    Dropped(
                        where,
                        f"{job.file!r} is not a CI file of the repository that was read",
                    )
                )
            elif not job.job.strip():
                dropped.append(Dropped(where, "names no job"))
            elif job.platform_check not in checks:
                dropped.append(
                    Dropped(
                        where,
                        f"unknown platform check {job.platform_check!r} (known: {', '.join(checks)})",
                    )
                )
            else:
                jobs += [
                    j.model_copy(update={"why": _why(j.why)})
                    for j in self._grounded([job], refs, where, dropped)
                ]

        value = AdoptionProposal(
            summary=_why(out.summary),
            **chosen,
            deploy_targets=deploy,
            build=build,
            ci_jobs=jobs,
        )

        return Validated(value, dropped)

    @staticmethod
    def _grounded(
        items: list[Item], refs: set[str], where: str, dropped: list[Dropped]
    ) -> list[Item]:
        result = ground(
            items,
            refs,
            lambda i: list(getattr(i, "evidence", [])),
            lambda i, known: i.model_copy(update={"evidence": known}),
            where,
        )
        dropped += [Dropped(where, d.reason) for d in result.dropped]

        return result.kept


__all__ = [
    "AdoptionCatalog",
    "AdoptionProposal",
    "AdoptionSource",
    "AdoptionTask",
    "BuildCommand",
    "CiJobMapping",
    "DeployTargetSuggestion",
    "Suggested",
]
