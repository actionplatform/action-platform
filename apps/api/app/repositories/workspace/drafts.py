"""Pending edits of an app: files changed through the API and not committed yet, kept in the database so every instance and worker applies the same ones."""

from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import delete, select

from action_platform.core.flow.local.repository import Repository
from app.core.db.models import Draft


def now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


class StaleDraft(Exception):
    """Pending edits made on files the branch has changed since, in lines both sides touch."""

    def __init__(self, paths: list[str]) -> None:
        super().__init__(", ".join(paths))
        self.paths = paths


class DraftStore:
    def __init__(self, database) -> None:
        self.database = database

    def files(self, registry_id: str) -> dict[str, str | None]:
        with self.database.session() as s:
            rows = s.scalars(
                select(Draft)
                .where(Draft.registry_id == registry_id)
                .order_by(Draft.path)
            )

            return {d.path: d.content for d in rows}

    def paths(self, registry_id: str) -> list[str]:
        return sorted(self.files(registry_id))

    def bases(self, registry_id: str) -> dict[str, str | None]:
        with self.database.session() as s:
            rows = s.scalars(select(Draft).where(Draft.registry_id == registry_id))

            return {d.path: d.base for d in rows}

    def replace(
        self,
        registry_id: str,
        files: dict[str, str | None],
        bases: dict[str, str] | None = None,
    ) -> None:
        with self.database.session() as s:
            s.execute(delete(Draft).where(Draft.registry_id == registry_id))

            for path, content in files.items():
                s.add(
                    Draft(
                        registry_id=registry_id,
                        path=path,
                        content=content,
                        base=(bases or {}).get(path),
                        updated_at=now(),
                    )
                )

    def clear(self, registry_id: str) -> None:
        self.replace(registry_id, {})

    def capture(self, registry_id: str, root: Path) -> list[str]:
        """Record everything the working tree has that HEAD does not, with the blob each file had at HEAD: the draft becomes exactly the current diff."""
        repo = Repository(root)
        files: dict[str, str | None] = {}
        bases: dict[str, str] = {}

        for relative in repo.changed_files():
            path = root / relative
            bases[relative] = repo.blob_at(relative)

            if path.is_file():
                try:
                    files[relative] = path.read_text(encoding="utf-8")
                except UnicodeDecodeError:
                    continue
            else:
                files[relative] = None

        self.replace(registry_id, files, bases)

        return sorted(files)

    def overlay(self, registry_id: str, root: Path) -> list[str]:
        """Write the draft on top of a clean checkout; a file the branch changed since the draft was made gets the draft merged into it, and lines both sides changed raise `StaleDraft`."""
        repo = Repository(root)
        files = self.files(registry_id)
        bases = self.bases(registry_id)
        merged: dict[str, str | None] = {}
        stale: list[str] = []

        for relative, content in files.items():
            base = bases.get(relative)

            if base is None or repo.blob_at(relative) == base:
                merged[relative] = content

                continue

            text = _merged(repo, root / relative, base, content)

            if text is None:
                stale.append(relative)
            else:
                merged[relative] = text

        if stale:
            raise StaleDraft(stale)

        for relative, content in merged.items():
            path = root / relative

            if content is None:
                if path.exists():
                    path.unlink()

                continue

            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")

        return sorted(files)


def _merged(repo: Repository, path: Path, base: str, content: str | None) -> str | None:
    """The draft's `content` merged onto the file the branch has now, from the blob it was made on; None when they cannot be combined."""
    if not base or content is None or not path.is_file():
        return None

    try:
        ours = path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        return None

    return repo.merge_text(ours, base, content)
