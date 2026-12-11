"""Feedback an agent sends from the MCP: filed as an issue on the platform's own repository with the platform's credentials, with nothing of the caller's organization in it."""

from __future__ import annotations

import hashlib
import re
import threading
import time
from collections.abc import Mapping
from typing import Protocol

from action_platform.abc.source_host import CreatesIssues
from action_platform.core.context import IssueRef
from action_platform.core.exception import ConfigError
from action_platform.providers.source import build_source_host
from app.core.errors import Refused, Upstream
from app.schemas.feedback import FeedbackRequest, FeedbackResult

REDACTED = "[redacted]"
REMEMBER_SECONDS = 24 * 60 * 60
REMEMBER_LIMIT = 2000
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


def fingerprint(request: FeedbackRequest) -> str:
    """The same for reports that name the same kind, title and happening, whatever their spacing and case."""
    words = " ".join(
        f"{request.kind} {request.title} {request.what_happened}".lower().split()
    )

    return hashlib.sha256(words.encode()).hexdigest()[:16]


class Limiter(Protocol):
    def allow(self, key: str) -> bool: ...


class Reported:
    """The issues filed lately by fingerprint, in memory like `RateLimiter`: a report repeated while this process lives answers the issue it opened."""

    def __init__(self) -> None:
        self.found: dict[str, tuple[IssueRef, float]] = {}
        self.lock = threading.Lock()

    def get(self, key: str) -> IssueRef | None:
        moment = time.monotonic()

        with self.lock:
            entry = self.found.get(key)

            if entry is None:
                return None

            if moment - entry[1] > REMEMBER_SECONDS:
                self.found.pop(key, None)

                return None

            return entry[0]

    def put(self, key: str, ref: IssueRef) -> None:
        moment = time.monotonic()

        with self.lock:
            if len(self.found) >= REMEMBER_LIMIT:
                oldest = min(self.found, key=lambda k: self.found[k][1])
                self.found.pop(oldest, None)

            self.found[key] = (ref, moment)


class FeedbackService:
    def __init__(
        self,
        env: Mapping[str, str],
        limiter: Limiter,
        reported: Reported,
    ) -> None:
        self.env = env
        self.limiter = limiter
        self.reported = reported

    def send(self, caller_id: str, request: FeedbackRequest) -> FeedbackResult:
        repo = self.env.get("AP_FEEDBACK_REPO", "").strip()
        token = self.env.get("AP_FEEDBACK_TOKEN", "").strip()

        if not repo or not token:
            raise Refused(503, "feedback is not enabled on this platform")

        if not self.limiter.allow(caller_id):
            raise Refused(429, "too much feedback sent; try again later")

        key = fingerprint(request)
        known = self.reported.get(key)

        if known is not None:
            return FeedbackResult(number=known.number, url=known.url, duplicate=True)

        host = self._host(repo, token)
        ref = host.create_issue(
            repo,
            redact(request.title),
            self._body(request),
            ["agent-feedback", LABELS[request.kind]],
        )
        self.reported.put(key, ref)

        return FeedbackResult(number=ref.number, url=ref.url, duplicate=False)

    def _host(self, repo: str, token: str) -> CreatesIssues:
        kind = self.env.get("AP_FEEDBACK_HOST", "github").strip() or "github"

        try:
            host = build_source_host(kind, repo, token=token)
        except ConfigError as e:
            raise Upstream(f"feedback cannot reach its tracker: {e}") from e

        if not isinstance(host, CreatesIssues):
            raise Upstream(f"the platform does not open issues on {kind}")

        return host

    @staticmethod
    def _body(request: FeedbackRequest) -> str:
        sections = [
            ("What happened", request.what_happened),
            ("Expected", request.expected),
            ("Tool", request.tool),
            ("Steps", request.steps),
        ]
        parts = [f"**Kind**: {request.kind}"]

        for heading, text in sections:
            if text.strip():
                parts.append(f"## {heading}\n{redact(text.strip())}")

        parts.append("Sent by an agent through the MCP `feedback_send` tool.")

        return "\n\n".join(parts)
