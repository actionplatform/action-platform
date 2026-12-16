"""What a git URL says about the repository behind it."""

import re
from urllib.parse import urlsplit

REPO_IN_URL = re.compile(r"[:/]([^/:]+/[^/]+?)(?:\.git)?$")
PATH_IN_URL = re.compile(
    r"^(?:[a-z][a-z0-9+.-]*://[^/]+/|[^@/]+@[^:/]+:)(.+?)(?:\.git)?/?$"
)


SCP_URL = re.compile(r"^[^@/]+@([^:/]+):(.+)$")


class GitUrl:
    def __init__(self, url: str | None) -> None:
        self.url = url or ""

    @property
    def key(self) -> str:
        """The same for every spelling of one repository: scheme, credentials, case, a trailing slash and `.git` do not count."""
        text = self.url.strip()
        match = SCP_URL.match(text)
        text = f"{match.group(1)}/{match.group(2)}" if match else text
        text = re.sub(
            r"^[a-z][a-z0-9+.-]*://(?:[^@/]*@)?", "", text, flags=re.IGNORECASE
        )

        return re.sub(r"(?:/+|\.git)+$", "", text).lower()

    @property
    def repo(self) -> str | None:
        """owner/name, whatever the scheme."""
        match = REPO_IN_URL.search(self.url)

        return match.group(1) if match else None

    @property
    def path(self) -> str | None:
        """Everything after the host: owner/name, or group/subgroup/name on GitLab."""
        match = PATH_IN_URL.match(self.url)

        return match.group(1) if match else self.repo

    @property
    def kind(self) -> str | None:
        """Which code host serves it: github, gitlab, bitbucket, or None."""
        if "github.com" in self.url:
            return "github"

        if "gitlab" in self.url:
            return "gitlab"

        if "bitbucket.org" in self.url:
            return "bitbucket"

        return None


def web_url(value: str | None, label: str = "url") -> str | None:
    """The URL trimmed, or None when empty; anything but an http(s) URL with a host is a ValueError."""
    text = (value or "").strip()

    if not text:
        return None

    try:
        parts = urlsplit(text)
        host = parts.hostname
    except ValueError:
        raise ValueError(f"{label} must be an http or https URL") from None

    if parts.scheme not in ("http", "https") or not host or len(text) > 2048:
        raise ValueError(f"{label} must be an http or https URL")

    return text
