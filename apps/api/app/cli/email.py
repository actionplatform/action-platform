"""`action-platform-api email-preview`."""

from __future__ import annotations

from datetime import datetime, timezone
from types import SimpleNamespace

import typer

from app.services.auth.recovery import reset_mail
from app.services.instance.mail import probe_mail
from app.services.organization.invitation_email import invitation_mail

KINDS = ("reset", "invitation", "test")
INSTANCE = "https://platform.example.com"


def sample(kind: str):
    user = SimpleNamespace(name="Ana Souza", email="ana@example.com", id="u1")

    if kind == "reset":
        return reset_mail(user, f"{INSTANCE}/reset-password?token=sample-token")

    if kind == "test":
        return probe_mail(user, INSTANCE)

    invitation = SimpleNamespace(
        email="bob@example.com",
        role="developer",
        expires_at=datetime(2026, 12, 5, tzinfo=timezone.utc),
    )
    organization = SimpleNamespace(name="Acme Inc.")
    inviter = SimpleNamespace(name="Ana Souza", email="ana@example.com", id="u1")

    return invitation_mail(
        invitation, organization, inviter, f"{INSTANCE}/invite/sample", True
    )


def email_preview(
    kind: str = typer.Argument(..., help=f"One of {', '.join(KINDS)}"),
    text: bool = typer.Option(False, "--text", help="Print the plain-text part"),
) -> None:
    """Print a sample email's HTML (or plain text) to stdout; nothing is sent."""
    if kind not in KINDS:
        raise typer.BadParameter(f"{kind!r} is not one of {', '.join(KINDS)}")

    mail = sample(kind)
    typer.echo(mail.text if text else mail.html)
