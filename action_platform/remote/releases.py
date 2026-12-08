"""One release of an app, found by its version or its tag among the releases the platform lists."""

from __future__ import annotations

from action_platform.core.exception import ActionPlatformError
from action_platform.core.release.tags import normalize_tag
from action_platform.remote.schemas import ReleaseRow


def find(rows: list[ReleaseRow], version: str) -> ReleaseRow:
    """The release named `version`: its tag (`v1.4.0`, `web/v1.4.0`) or a bare `1.4.0`, which means `v1.4.0`."""
    wanted = normalize_tag(version)
    found = next(
        (
            r
            for r in rows
            if wanted in (r.tag, normalize_tag(r.tag)) or r.tag == version
        ),
        None,
    )

    if found is None:
        raise ActionPlatformError(
            f"no release {version!r} for this app: the releases list shows them"
        )

    return found
