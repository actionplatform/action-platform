"""What an app may be called: its name is part of every AWS resource name the platform makes for it."""

from __future__ import annotations

from app.core.errors import Invalid
from app.core.shared.ids import HYPHEN_RULE, hyphens_ok
from app.repositories.workspace.registry import name_from_url


def check_app_name(name: str) -> None:
    if not hyphens_ok(name):
        raise Invalid(f"the app name {name} {HYPHEN_RULE}")


def check_app_url(url: str) -> None:
    check_app_name(name_from_url(url.strip()))
