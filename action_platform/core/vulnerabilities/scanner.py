"""The dependencies of a repository at one ref, read from its code host without a clone, and the known vulnerabilities that affect them."""

from __future__ import annotations

from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, field, replace
from typing import Any

from action_platform.abc.source_host import ReadsRepository
from action_platform.core.vulnerabilities.advisory import Advisory, advisory
from action_platform.core.vulnerabilities.lockfiles import lockfile_of, parse
from action_platform.core.vulnerabilities.osv import Hit, OsvClient
from action_platform.core.vulnerabilities.packages import Package
from action_platform.core.vulnerabilities.toolchain import WORKFLOWS, Toolchain, detect

Records = Callable[[Hit], "dict[str, Any] | None"]


@dataclass(frozen=True)
class Inventory:
    ref: str
    lockfiles: tuple[str, ...]
    packages: tuple[Package, ...]


@dataclass(frozen=True)
class Finding:
    package: Package
    advisory: Advisory
    record: dict[str, Any] = field(default_factory=dict, compare=False)


def _join(root: str, name: str) -> str:
    root = root.strip("/")

    return f"{root}/{name}" if root else name


def _merge(found: Iterable[Package]) -> list[Package]:
    merged: dict[tuple[str, str, str], Package] = {}

    for pkg in found:
        if not pkg.name or not pkg.version:
            continue

        known = merged.get(pkg.key)

        if known is None:
            merged[pkg.key] = pkg
            continue

        better = known

        if known.dev is not False and pkg.dev is not True:
            better = replace(better, dev=pkg.dev)

        if pkg.direct and not known.direct:
            better = replace(better, direct=True)

        if pkg.path and (not known.path or len(pkg.path) < len(known.path)):
            better = replace(better, path=pkg.path)

        merged[pkg.key] = better

    return list(merged.values())


class Scanner:
    def __init__(self, reader: ReadsRepository, repo: str) -> None:
        self.reader = reader
        self.repo = repo

    def inventory(self, ref: str, roots: Sequence[str] = ("",)) -> Inventory:
        """Every lockfile directly in each of `roots` at `ref`, and the packages they pin."""
        files: list[str] = []
        found: list[Package] = []

        for root in dict.fromkeys(r.strip("/") for r in roots):
            listed = self.reader.listing(self.repo, ref, root)
            names = {p.rsplit("/", 1)[-1] for p in listed}

            for name in sorted(names):
                lock = lockfile_of(name)

                if lock is None:
                    continue

                path = _join(root, name)
                text = self.reader.file(self.repo, ref, path)

                if text is None:
                    continue

                companion = None

                if lock.companion and lock.companion in names:
                    companion = self.reader.file(
                        self.repo, ref, _join(root, lock.companion)
                    )

                files.append(path)
                found += parse(path, text, companion)

        return Inventory(ref, tuple(files), tuple(_merge(found)))

    def toolchains(self, ref: str, roots: Sequence[str] = ("",)) -> list[Toolchain]:
        """What CI and each of `roots` say the dependencies are installed with at `ref`."""
        texts: dict[str, str | None] = {}

        def read(path: str) -> str | None:
            if path not in texts:
                texts[path] = self.reader.file(self.repo, ref, path.strip("/"))

            return texts[path]

        workflows = [
            p
            for p in self.reader.listing(self.repo, ref, WORKFLOWS)
            if p.endswith((".yml", ".yaml"))
        ]

        return detect(read, workflows, roots)


def findings(
    packages: Sequence[Package], client: OsvClient, records: Records | None = None
) -> list[Finding]:
    """The vulnerabilities OSV knows for each package; `records` gives a record from a cache before OSV is asked for it."""
    hits = client.query(packages) if packages else []
    seen: dict[str, dict[str, Any]] = {}
    out: list[Finding] = []

    for pkg, rows in zip(packages, hits, strict=False):
        for hit in rows:
            record = seen.get(hit.id)

            if record is None:
                record = (records(hit) if records else None) or client.vuln(hit.id)
                seen[hit.id] = record

            if record:
                out.append(Finding(pkg, advisory(record, pkg), record))

    return out
