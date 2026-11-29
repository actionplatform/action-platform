"""The process's standard streams: UTF-8 on Windows, whose console code page (cp1252, cp850) cannot encode what rich prints."""

from __future__ import annotations

import codecs
import sys


def utf8() -> None:
    """Reconfigure stdout and stderr to UTF-8 with `errors="replace"` on Windows; elsewhere, and for a stream that cannot be reconfigured, nothing changes."""
    if sys.platform != "win32":
        return

    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)

        if reconfigure is None or _is_utf8(getattr(stream, "encoding", None)):
            continue

        reconfigure(encoding="utf-8", errors="replace")


def _is_utf8(encoding: str | None) -> bool:
    if not encoding:
        return False

    try:
        return codecs.lookup(encoding).name == "utf-8"
    except LookupError:
        return False
