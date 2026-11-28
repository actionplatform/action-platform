"""The message an owner sends to see email work."""

from __future__ import annotations

from app.core.db.models import User
from app.core.shared.email_layout import Content, render
from app.core.shared.mail import Mail


def probe_mail(user: User, instance: str = "") -> Mail:
    text, html = render(
        Content(
            title="Email works",
            preheader="This is a test message from your Action Platform instance.",
            greeting=f"Hi {user.name},",
            paragraphs=[
                "This is a test message from your Action Platform instance. "
                "Invitations and password resets reach people the same way."
            ],
            reason="You received this email because an owner sent a test message from the instance settings.",
            instance=instance,
        )
    )

    return Mail(user.email, "Action Platform test email", text, html)
