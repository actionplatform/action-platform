"""What a feedback report says: redacted text, a stable fingerprint and the issue body."""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass

MAIN_REPO = "actionplatform/action-platform"
REDACTED = "[redacted]"
SECRETS = (
    re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{20,}\b"),
    re.compile(r"\bgithub_pat_[A-Za-z0-9_]{20,}\b"),
    re.compile(r"\bglpat-[A-Za-z0-9_-]{15,}\b"),
    re.compile(r"\bsk-[A-Za-z0-9_-]{20,}\b"),
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    re.compile(r"\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\b"),
    re.compile(r"(?i)\bbearer\s+[A-Za-z0-9._~+/=-]{12,}"),
    re.compile(
        r"(?i)\b(token|secret|password|passwd|api[_-]?key|authorization)\b(\s*[:=]\s*)\S+"
    ),
    re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+"),
)
LABELS = {"bug": "bug", "friction": "enhancement", "idea": "enhancement"}


def redact(text: str) -> str:
    """`text` with every token, credential and email address replaced."""
    for pattern in SECRETS:
        if pattern.groups >= 2:
            text = pattern.sub(lambda m: f"{m.group(1)}{m.group(2)}{REDACTED}", text)
        else:
            text = pattern.sub(REDACTED, text)

    return text


def fingerprint(kind: str, title: str, what_happened: str) -> str:
    """The same for reports that name the same kind, title and happening, whatever their spacing and case."""
    words = " ".join(f"{kind} {title} {what_happened}".lower().split())

    return hashlib.sha256(words.encode()).hexdigest()[:16]


@dataclass(frozen=True)
class Report:
    kind: str
    title: str
    what_happened: str
    expected: str = ""
    tool: str = ""
    steps: str = ""

    @property
    def fingerprint(self) -> str:
        return fingerprint(self.kind, self.title, self.what_happened)

    @property
    def labels(self) -> list[str]:
        return ["agent-feedback", LABELS[self.kind]]


def compose(report: Report, signature: str) -> str:
    """The issue body: each non-empty section redacted, then the `signature` line."""
    sections = [
        ("What happened", report.what_happened),
        ("Expected", report.expected),
        ("Tool", report.tool),
        ("Steps", report.steps),
    ]
    parts = [f"**Kind**: {report.kind}"]

    for heading, text in sections:
        if text.strip():
            parts.append(f"## {heading}\n{redact(text.strip())}")

    parts.append(signature)

    return "\n\n".join(parts)
