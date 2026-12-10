"""Hub packages for the hub tests: a skill that passes the quality gate, as files and as the zip a version upload carries."""

from __future__ import annotations

import base64

from app.modules.hub.services import pack

SLUG = "deploy-checks"
BODY = """
# Deploy checks

## When to use

Use it before every release of a service so that nothing ships with a red pipeline or a pending migration.

## Steps

1. Read the checklist in [the checklist](references/checklist.md).
2. Run the script `scripts/check.sh` against the target environment.
3. Report the result with the evidence the script printed.

### Evidence

Keep the output of each step for the release notes.
"""


def skill(version: str = "1.0.0", body: str = BODY, **extra: bytes) -> dict[str, bytes]:
    head = (
        f"---\nname: {SLUG}\n"
        "description: Run the pre-deploy checks of a service. Use when a release is about to go out and the team wants a go or no-go.\n"
        f"version: {version}\nlicense: MIT\n---\n"
    )
    files = {
        "SKILL.md": (head + body).encode(),
        "CHANGELOG.md": f"# Changelog\n\n## {version}\n\n- Adds the migration check.\n".encode(),
        "references/checklist.md": b"# Checklist\n\n- pipeline is green\n",
        "scripts/check.sh": b"#!/bin/sh\necho ok\n",
    }
    files.update(extra)

    return files


def archive(version: str = "1.0.0", **extra: bytes) -> bytes:
    return pack(skill(version, **extra))


def upload(version: str = "1.0.0", content: bytes | None = None, **body) -> dict:
    data = content if content is not None else archive(version)

    return {
        "version": version,
        "content": base64.b64encode(data).decode(),
        "targets": ["claude"],
        **body,
    }
