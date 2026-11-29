from dataclasses import asdict
from pathlib import Path

from action_platform.core.flow import gitflow
from action_platform.core.flow.local.repository import Repository
from action_platform.core.release.release import STABLE_BRANCHES
from action_platform.core.release.tags import split_tag
from action_platform.core.wiring import wired
from app.repositories.workspace.registry import Registry


class GitStateService:
    """What a checkout's git says: the git-flow audit, commits, tags, releases and branches."""

    def __init__(self, registry: Registry) -> None:
        self.registry = registry

    def gitflow(self, root: Path) -> dict:
        report = wired.gitflow(root).audit()
        data = asdict(report)
        data["ok"] = report.ok

        return data

    def commits(self, root: Path, limit: int) -> list[dict]:
        out = Repository(root).run(
            ["log", f"-{limit}", "--format=%h%x1f%s%x1f%an%x1f%ad", "--date=short"]
        )

        return [
            dict(
                zip(
                    ("sha", "subject", "author", "date"),
                    line.split("\x1f"),
                    strict=False,
                )
            )
            for line in out.splitlines()
            if line
        ]

    def tags(self, root: Path) -> list[str]:
        return list(reversed(Repository(root).tags()))

    def releases(self, root: Path) -> list[dict]:
        out = Repository(root).run(
            [
                "for-each-ref",
                "--sort=-creatordate",
                "--format=%(refname:short)|%(creatordate:short)|%(*objectname:short)%(objectname:short)|%(subject)",
                "refs/tags",
            ]
        )
        rows = [line.split("|", 3) for line in out.splitlines() if line]
        releases = []

        for i, (tag, date, sha, subject) in enumerate(rows):
            component, version = split_tag(tag)
            releases.append(
                {
                    "tag": tag,
                    "component": component,
                    "version": version,
                    "date": date,
                    "sha": sha[:7],
                    "subject": subject,
                    "prerelease": "-" in version,
                    "latest": i == 0,
                }
            )

        return releases

    def branches(self, root: Path) -> list[dict]:
        out = Repository(root).run(
            [
                "for-each-ref",
                "--sort=-committerdate",
                "--format=%(refname:short)|%(committerdate:short)|%(objectname:short)",
                "refs/remotes/origin",
            ]
        )
        rows = [line.rsplit("|", 2) for line in out.splitlines() if line]
        names = [
            (ref.removeprefix("origin/"), date, sha)
            for ref, date, sha in rows
            if ref != "origin/HEAD"
        ]

        return [
            {
                "name": name,
                "date": date,
                "sha": sha,
                "kind": gitflow.kind_of(name),
                "protected": name in gitflow.current().protected,
                "stable": name in STABLE_BRANCHES,
                "problem": gitflow.check_branch(name),
            }
            for name, date, sha in names
        ]
