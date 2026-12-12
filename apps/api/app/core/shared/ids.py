"""Identifiers and slugs."""

import re
import uuid


def new_id() -> str:
    return str(uuid.uuid4())


def slugify(value: str) -> str:
    return re.sub(r"-+", "-", re.sub(r"[^a-z0-9]+", "-", value.strip().lower())).strip(
        "-"
    )


HYPHEN_RULE = "cannot start or end with a hyphen or hold two hyphens in a row: resource names join an organization and an app with a double hyphen"


def hyphens_ok(value: str) -> bool:
    return not (value.startswith("-") or value.endswith("-") or "--" in value)
