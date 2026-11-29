"""The GitHub App permission each REST call needs, named the way GitHub's settings page names it."""

from __future__ import annotations

import re
from urllib.parse import urlparse

LABELS = {
    "actions": "Actions",
    "administration": "Administration",
    "checks": "Checks",
    "contents": "Contents",
    "issues": "Issues",
    "members": "Members",
    "metadata": "Metadata",
    "organization_projects": "Projects",
    "pull_requests": "Pull requests",
    "statuses": "Commit statuses",
    "workflows": "Workflows",
}

REPO = r"^/repos/[^/]+/[^/]+"
RULES: list[tuple[re.Pattern[str], str]] = [
    (re.compile(p), name)
    for p, name in [
        (REPO + r"/issues(/|$)", "issues"),
        (REPO + r"/commits/[^/]+/check-runs", "checks"),
        (REPO + r"/commits/[^/]+/status", "statuses"),
        (REPO + r"/actions/", "actions"),
        (REPO + r"/pulls", "pull_requests"),
        (
            REPO + r"/(rulesets|rules/|branches/[^/]+/protection|vulnerability-alerts)",
            "administration",
        ),
        (REPO + r"/(contents|git|releases|compare|commits|tarball)", "contents"),
        (r"^/(orgs/[^/]+/repos|user/repos)", "administration"),
        (r"^/orgs/[^/]+/(teams|members|memberships)", "members"),
        (REPO + r"$", "metadata"),
    ]
]


def label(name: str, level: str) -> str:
    return f"{LABELS.get(name, name.replace('_', ' ').capitalize())} ({level})"


def required(method: str, url: str) -> tuple[str, str] | None:
    path = re.sub(r"^/api/v3", "", urlparse(url).path)

    for pattern, name in RULES:
        if pattern.search(path):
            return name, "read" if method.upper() == "GET" else "write"

    return None
