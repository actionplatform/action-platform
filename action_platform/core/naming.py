"""Cloud resource names that always fit their service's length limit, and stay the same from one deploy to the next."""

from __future__ import annotations

import hashlib

DIGEST = 6
PREFIX_MAX = 53


def fit(head: str, tail: str, limit: int) -> str:
    """`head + tail` when it fits `limit`; else `head` intact, `tail` cut, and 6 hex chars of the full name's sha256."""
    name = head + tail

    if len(name) <= limit:
        return name

    room = limit - len(head) - DIGEST - 1

    if room < 0:
        raise ValueError(f"{head!r} leaves no room within {limit} characters")

    digest = hashlib.sha256(name.encode()).hexdigest()[:DIGEST]

    return f"{head}{tail[:room].rstrip('-')}-{digest}"


def aws_app_prefix(organization: str, app: str) -> str:
    """`ap-<org>--<app>-`, every slug whole: the prefix a connected AWS account scopes an app's new resources by, named `<prefix>-<scope>`. Slugs never hold `--`, so `ap-<org>--<app>--` is the start of this app's names only, and never of names made before, which have the project right after `ap-<org>-`."""
    return f"ap-{organization}--{app}-"


def aws_prefix(organization: str, project: str, app: str) -> str:
    """`ap-<org>-<project>-<app>`, within `PREFIX_MAX` and always starting `ap-<org>-`: the prefix of the resources made before `aws_app_prefix`."""
    return fit(f"ap-{organization}", f"-{project}-{app}", PREFIX_MAX)
