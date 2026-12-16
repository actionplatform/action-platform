"""Files a feedback report from the user's own machine: as the user through `gh`, as the user through the GitHub API with their token, or as a pre-filled link they open themselves."""

from __future__ import annotations

import json
import math
import os
import shutil
import subprocess
import time
from collections.abc import Mapping
from pathlib import Path
from typing import Protocol
from urllib.parse import quote, urlencode

from pydantic import BaseModel

from action_platform.core import home, rest
from action_platform.core.exception import ActionPlatformError, ProviderError
from action_platform.core.feedback.report import MAIN_REPO, Report, compose, redact

LIMIT = 10
WINDOW = 3600
URL_LIMIT = 7500
API = "https://api.github.com"
SIGNATURE = "Sent from the local `feedback` tool of Action Platform."
TRUNCATED = "\n\n[truncated: the report was too long for a link]"
BOUNDS = {
    "title": (5, 120),
    "what_happened": (10, 4000),
    "expected": (0, 2000),
    "tool": (0, 120),
    "steps": (0, 4000),
}
KINDS = ("bug", "friction", "idea")


class Feedback(BaseModel):
    """What filing a report came to: the issue, or the link that files it."""

    url: str
    filed: bool = True
    number: int | None = None
    duplicate: bool = False
    truncated: bool = False
    message: str = ""


class Unavailable(Exception):
    """A way of filing that cannot be used here; the next one is tried."""


class Channel(Protocol):
    def find(self, marker: str) -> Feedback | None: ...

    def create(self, title: str, body: str, labels: list[str]) -> Feedback: ...


def _filed(url: str) -> Feedback:
    tail = url.rstrip("/").rsplit("/", 1)[-1]

    if not tail.isdigit():
        raise Unavailable("no issue came back")

    return Feedback(url=url, number=int(tail))


class Gh:
    def __init__(self, repo: str) -> None:
        self.repo = repo

    @staticmethod
    def installed() -> bool:
        return shutil.which("gh") is not None

    def run(self, args: list[str], stdin: str | None = None) -> str:
        try:
            done = subprocess.run(
                [shutil.which("gh") or "gh", *args],
                input=stdin,
                capture_output=True,
                text=True,
                timeout=60,
            )
        except (OSError, subprocess.SubprocessError) as e:
            raise Unavailable(str(e)) from e

        if done.returncode != 0:
            raise Unavailable(done.stderr.strip() or "gh failed")

        return done.stdout

    def find(self, marker: str) -> Feedback | None:
        out = self.run(
            [
                "issue",
                "list",
                "--repo",
                self.repo,
                "--state",
                "open",
                "--search",
                f"{marker} in:body",
                "--json",
                "number,url",
                "--limit",
                "1",
            ]
        )

        try:
            rows = json.loads(out or "[]")
        except ValueError as e:
            raise Unavailable("gh answered something unreadable") from e

        if not rows:
            return None

        return Feedback(url=rows[0]["url"], number=rows[0]["number"], duplicate=True)

    def create(self, title: str, body: str, labels: list[str]) -> Feedback:
        base = ["issue", "create", "--repo", self.repo, "--title", title]

        try:
            return _filed(
                self.run([*base, "--body-file", "-", *_flags(labels)], body).strip()
            )
        except Unavailable as e:
            if "label" not in str(e).lower():
                raise

        return _filed(self.run([*base, "--body-file", "-"], body).strip())


def _flags(labels: list[str]) -> list[str]:
    return [part for label in labels for part in ("--label", label)]


class Api:
    def __init__(self, repo: str, token: str) -> None:
        self.repo = repo
        self.headers = {
            "authorization": f"Bearer {token}",
            "accept": "application/vnd.github+json",
        }

    def call(self, method: str, url: str, body: dict | None = None) -> dict:
        try:
            return rest.call(method, url, self.headers, body) or {}
        except ProviderError as e:
            raise Unavailable(str(e)) from e

    def find(self, marker: str) -> Feedback | None:
        query = quote(f'repo:{self.repo} is:issue is:open "{marker}" in:body')
        found = self.call("GET", f"{API}/search/issues?q={query}&per_page=1")
        items = found.get("items") or []

        if not items:
            return None

        return Feedback(
            url=items[0]["html_url"], number=items[0]["number"], duplicate=True
        )

    def create(self, title: str, body: str, labels: list[str]) -> Feedback:
        url = f"{API}/repos/{self.repo}/issues"

        try:
            made = self.call(
                "POST", url, {"title": title, "body": body, "labels": labels}
            )
        except Unavailable as e:
            if "label" not in str(e).lower():
                raise

            made = self.call("POST", url, {"title": title, "body": body})

        if not made.get("html_url") or not made.get("number"):
            raise Unavailable("no issue came back")

        return Feedback(url=made["html_url"], number=made["number"])


def check(report: Report) -> None:
    """Refuse a report outside the bounds the platform's own feedback keeps."""
    if report.kind not in KINDS:
        raise ActionPlatformError(f"kind is one of {', '.join(KINDS)}")

    for name, (low, high) in BOUNDS.items():
        size = len(getattr(report, name).strip())

        if size < low or size > high:
            raise ActionPlatformError(
                f"{name} takes {low} to {high} characters"
                if low
                else f"{name} takes at most {high} characters"
            )


def prefilled(repo: str, title: str, body: str, labels: list[str]) -> tuple[str, bool]:
    """The new-issue link for the report, with the body cut to fit the length GitHub accepts; and whether it was cut."""

    def link(text: str) -> str:
        query = urlencode(
            {"title": title, "body": text, "labels": ",".join(labels)},
            quote_via=quote,
        )

        return f"https://github.com/{repo}/issues/new?{query}"

    if len(link(body)) <= URL_LIMIT:
        return link(body), False

    low, high = 0, len(body)

    while low < high:
        middle = (low + high + 1) // 2

        if len(link(body[:middle] + TRUNCATED)) <= URL_LIMIT:
            low = middle
        else:
            high = middle - 1

    return link(body[:low] + TRUNCATED), True


class Sender:
    def __init__(
        self,
        env: Mapping[str, str] | None = None,
        state: Path | None = None,
        repo: str = MAIN_REPO,
    ) -> None:
        self.env = os.environ if env is None else env
        self.state = state or home.home("") / "feedback.json"
        self.repo = repo

    def channels(self) -> list[Channel]:
        found: list[Channel] = []

        if Gh.installed():
            found.append(Gh(self.repo))

        token = (self.env.get("GH_TOKEN") or self.env.get("GITHUB_TOKEN") or "").strip()

        if token:
            found.append(Api(self.repo, token))

        return found

    def recent(self) -> list[float]:
        try:
            stamps = json.loads(self.state.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return []

        now = time.time()

        return [s for s in stamps if isinstance(s, int | float) and now - s < WINDOW]

    def wait_message(self, stamps: list[float]) -> str:
        minutes = max(1, math.ceil((min(stamps) + WINDOW - time.time()) / 60))
        unit = "minute" if minutes == 1 else "minutes"

        return (
            f"too much feedback sent from this machine: {len(stamps)} of {LIMIT} "
            f"per hour used, retry in {minutes} {unit}"
        )

    def remember(self, stamps: list[float]) -> None:
        try:
            self.state.parent.mkdir(parents=True, exist_ok=True)
            self.state.write_text(json.dumps([*stamps, time.time()]), encoding="utf-8")
        except OSError:
            return

    def send(self, report: Report) -> Feedback:
        check(report)
        stamps = self.recent()

        if len(stamps) >= LIMIT:
            raise ActionPlatformError(self.wait_message(stamps))

        title = redact(report.title.strip())
        marker = f"<!-- feedback:{report.fingerprint} -->"
        body = f"{marker}\n\n{compose(report, SIGNATURE)}"

        for channel in self.channels():
            try:
                known = channel.find(report.fingerprint)

                if known is not None:
                    return known

                made = channel.create(title, body, report.labels)
            except Unavailable:
                continue

            self.remember(stamps)

            return made

        link, cut = prefilled(self.repo, title, body, report.labels)
        self.remember(stamps)
        note = "open the link to file the report with your own GitHub account"

        return Feedback(
            url=link,
            filed=False,
            truncated=cut,
            message=f"{note}; the text was cut to fit the link" if cut else note,
        )


def send(report: Report, sender: Sender | None = None) -> Feedback:
    return (sender or Sender()).send(report)
