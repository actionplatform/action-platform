"""Project types the platform knows, with the label, description and scope kind used when a templates index leaves them out."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ProjectType:
    id: str
    label: str
    description: str
    scope_kind: str


PROJECT_TYPES: dict[str, ProjectType] = {
    t.id: t
    for t in (
        ProjectType(
            "web",
            "Web application",
            "API, backend service or frontend application.",
            "web",
        ),
        ProjectType(
            "static",
            "Static site",
            "Pages built to files and served from a CDN or object storage.",
            "static",
        ),
        ProjectType(
            "worker",
            "Worker",
            "A long-running process that consumes a queue.",
            "worker",
        ),
        ProjectType(
            "job",
            "Job",
            "A command that runs once and exits, started by a scheduler.",
            "job",
        ),
        ProjectType(
            "automation",
            "Automation",
            "Scripts and jobs run by hand or by an external scheduler.",
            "job",
        ),
        ProjectType(
            "library",
            "Library",
            "Reusable package or module published to a registry.",
            "library",
        ),
        ProjectType(
            "cli",
            "Command-line tool",
            "A command-line app released as binaries on the code host.",
            "library",
        ),
        ProjectType(
            "mobile",
            "Mobile app",
            "An iOS and Android app built and submitted by its own workflow.",
            "library",
        ),
        ProjectType(
            "desktop",
            "Desktop app",
            "A desktop app released as installers on the code host.",
            "library",
        ),
        ProjectType("docs", "Documentation", "Documentation site.", "static"),
        ProjectType(
            "plugin",
            "Plugin",
            "Extension for a host system, which imposes the language.",
            "library",
        ),
        ProjectType(
            "empty", "Empty project", "Only platform.toml and .code_quality/.", "web"
        ),
    )
}

DEFAULT_SCOPE_KIND = "web"


def known(type_: str) -> ProjectType | None:
    return PROJECT_TYPES.get(type_)


def scope_kind_for(type_: str | None) -> str:
    """The kind a scope of this project type takes when it names none."""
    found = PROJECT_TYPES.get(type_ or "")

    return found.scope_kind if found else DEFAULT_SCOPE_KIND


def names() -> str:
    return ", ".join(PROJECT_TYPES)
