"""Package.resolved v1, v2 and v3; Package.swift tells which packages are direct."""

from __future__ import annotations

import json
import re
from typing import Any

from action_platform.core.vulnerabilities.packages import (
    SWIFT,
    Package,
    osv_name,
    package,
)

_URL = re.compile(r'url:\s*"([^"]+)"')


def package_resolved(
    path: str, text: str, companion: str | None = None
) -> list[Package]:
    data: dict[str, Any] = json.loads(text)
    pins = data.get("pins")

    if pins is None:
        pins = (data.get("object") or {}).get("pins") or []

    declared = (
        None
        if companion is None
        else {osv_name(SWIFT, u) for u in _URL.findall(companion)}
    )
    out = []

    for pin in pins:
        location = pin.get("location") or pin.get("repositoryURL")
        version = (pin.get("state") or {}).get("version")

        if not location or not version:
            continue

        name = osv_name(SWIFT, location)
        out.append(
            package(
                SWIFT,
                name,
                version,
                path,
                None if declared is None else name in declared,
            )
        )

    return out
