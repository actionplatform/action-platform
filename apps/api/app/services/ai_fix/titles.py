"""What a Fix with AI run works on, and the Conventional Commit title its change takes."""

from __future__ import annotations

from app.core.db.models import App

SECURITY = "security_fix_ai"
CI = "ci_fix_ai"
KINDS = (SECURITY, CI)


def title_of(kind: str, app: App, run: int | None = None) -> str:
    if kind == CI:
        return f"fix(ci): make the failed run{f' #{run}' if run else ''} of {app.name} pass"

    return f"fix(security): fix the vulnerabilities of {app.name} the dependency bump leaves"


__all__ = ["CI", "KINDS", "SECURITY", "title_of"]
