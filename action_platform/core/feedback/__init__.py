"""Feedback about the platform itself: redaction, fingerprint and report body shared by the hosted API and the local tool, and the local tool that files it from the user's own machine."""

from action_platform.core.feedback.report import (
    LABELS,
    MAIN_REPO,
    REDACTED,
    Report,
    compose,
    fingerprint,
    redact,
)
from action_platform.core.feedback.send import KINDS, Feedback, Sender, send

__all__ = [
    "KINDS",
    "LABELS",
    "MAIN_REPO",
    "REDACTED",
    "Feedback",
    "Report",
    "Sender",
    "compose",
    "fingerprint",
    "redact",
    "send",
]
