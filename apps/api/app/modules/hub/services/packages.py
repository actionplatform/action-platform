"""A package travels as a zip archive; inside it is a mapping of relative path to bytes."""

from __future__ import annotations

import io
import zipfile

from action_platform.core.hub.lint.rules.common import unsafe
from app.core.errors import Invalid
from app.modules.hub.services.errors import TooLarge


def unpack(archive: bytes, limit: int) -> dict[str, bytes]:
    """The files of `archive`; a path escaping the package, an unreadable archive or more than `limit` bytes once unpacked is refused."""
    try:
        bundle = zipfile.ZipFile(io.BytesIO(archive))
    except zipfile.BadZipFile as error:
        raise Invalid("the content is not a zip archive") from error

    with bundle:
        entries = [entry for entry in bundle.infolist() if not entry.is_dir()]
        bad = sorted(entry.filename for entry in entries if unsafe(entry.filename))

        if bad:
            raise Invalid(f"a file path escapes the package: {', '.join(bad[:5])}")

        if sum(entry.file_size for entry in entries) > limit:
            raise TooLarge(f"the package is larger than {limit} bytes once unpacked")

        files = {entry.filename: bundle.read(entry) for entry in entries}

    return files


def paths(archive: bytes) -> list[str]:
    with zipfile.ZipFile(io.BytesIO(archive)) as bundle:
        return sorted(e.filename for e in bundle.infolist() if not e.is_dir())


def pack(files: dict[str, bytes]) -> bytes:
    buffer = io.BytesIO()

    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as bundle:
        for path, content in sorted(files.items()):
            bundle.writestr(path, content)

    return buffer.getvalue()
