"""HTTP client for a hosted Action Platform (apps/web at `server`).

Every call goes to `/api/v1/...` on the web app, which checks the bearer
token and forwards to the Python API running next to it. Answers come back
as the models in `remote.schemas`, the same ones the MCP tools declare.
`Remote` composes one class per resource from `remote.resources`; the
transport and the device-flow login live here.
"""

from __future__ import annotations

import getpass
import http.client
import json
import re
import socket
import time
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
from collections.abc import Iterator
from typing import Any

from action_platform import __version__
from action_platform.core.exception import ActionPlatformError
from action_platform.core.security import destination
from action_platform.remote.credentials import Credentials, load, save
from action_platform.remote.resources import (
    AccessAPI,
    AdoptionAPI,
    AgentSessionsAPI,
    AiAPI,
    AiFixAPI,
    ApprovalsAPI,
    AppsAPI,
    ChangeRunsAPI,
    CiAPI,
    ConfigurationAPI,
    ConnectionsAPI,
    ContextAPI,
    DeployAPI,
    DirectoryAPI,
    EventsAPI,
    FeedbackAPI,
    FlowAPI,
    FreezesAPI,
    GithubAPI,
    HubAPI,
    InsightsAPI,
    JobsAPI,
    LiveAPI,
    MatrixAPI,
    ObserveAPI,
    ProtectionAPI,
    ReleaseNotesAPI,
    SecretsAPI,
    SecurityAPI,
)
from action_platform.remote.resources.base import (
    INIT_SECONDS,
    JOB_FINISHED,
    JOB_POLL_SECONDS,
    JOB_WAIT_SECONDS,
    REQUEST_SECONDS,
    _as,
)
from action_platform.remote.schemas import (
    Me,
)

CLIENT_ID = "action-platform-cli"
DEVICE_GRANT = "urn:ietf:params:oauth:grant-type:device_code"
MAX_POLL_FAILURES = 5


TOKEN_RE = re.compile(r"[A-Za-z0-9_-]{20,}\.[A-Za-z0-9_-]{20,}\.[A-Za-z0-9_-]{20,}")


def redact(text: str) -> str:
    """Never echo a bearer token that a proxy or an upstream error happened to reflect."""
    return TOKEN_RE.sub("[redacted]", text)


class RemoteError(ActionPlatformError):
    """An HTTP error from the platform: `detail` is the human message, `code` the machine one when the server sends both (OAuth's `error` + `error_description`), `next_step` the call the platform names to move past it."""

    def __init__(
        self,
        status: int,
        detail: str,
        code: str | None = None,
        next_step: str | None = None,
        retry_after: int | None = None,
    ) -> None:
        super().__init__(f"{status}: {detail}")
        self.status = status
        self.detail = detail
        self.code = code or detail
        self.next_step = next_step
        self.retry_after = retry_after


def _headers(
    token: str | None,
    client: str | None,
    organization: str | None,
    accept: str = "application/json",
) -> dict[str, str]:
    headers = {"accept": accept, "user-agent": f"action-platform/{__version__}"}

    if client:
        headers["x-action-platform-client"] = client[:80]

    if token:
        headers["authorization"] = f"Bearer {token}"

    if organization:
        headers["x-organization"] = organization

    return headers


def _seconds(value: Any) -> int | None:
    """A wait in whole seconds from a body field or a header; None when it is not a positive number."""
    try:
        seconds = int(float(value))
    except (TypeError, ValueError):
        return None

    return seconds if seconds > 0 else None


def _failure(e: urllib.error.HTTPError) -> RemoteError:
    """The platform's HTTP error as a `RemoteError`, with any echoed token redacted."""
    raw = e.read()

    try:
        payload = json.loads(raw)
    except ValueError:
        payload = {"detail": raw.decode(errors="replace") or e.reason}

    if not isinstance(payload, dict):
        payload = {"detail": str(payload)}

    coded = payload.get("detail")
    wait = _seconds(
        payload.get("retry_after")
        or (coded.get("retry_after") if isinstance(coded, dict) else None)
        or (e.headers.get("retry-after") if e.headers else None)
    )

    if isinstance(coded, dict):
        payload = {
            "detail": coded.get("detail"),
            "error": coded.get("code"),
            "next_step": coded.get("next_step"),
        }

    detail = redact(
        str(
            payload.get("detail")
            or payload.get("error_description")
            or payload.get("error")
            or payload
        )
    )
    code = payload.get("error") if isinstance(payload.get("error"), str) else None
    step = payload.get("next_step")

    return RemoteError(
        e.code,
        str(detail),
        code,
        step if isinstance(step, str) else None,
        wait,
    )


def _request(
    method: str,
    url: str,
    body: dict | None = None,
    token: str | None = None,
    timeout: float = REQUEST_SECONDS,
    client: str | None = None,
    organization: str | None = None,
) -> Any:
    data = json.dumps(body).encode() if body is not None else None
    headers = _headers(token, client, organization)

    if data is not None:
        headers["content-type"] = "application/json"

    req = urllib.request.Request(url, data=data, method=method, headers=headers)

    try:
        with destination.urlopen(req, timeout=timeout) as res:
            raw = res.read()

            if res.headers.get_content_type() == "application/zip":
                return {
                    "content": raw,
                    "sha256": res.headers.get("x-content-sha256") or "",
                }

            return json.loads(raw) if raw else None
    except urllib.error.HTTPError as e:
        raise _failure(e) from e
    except urllib.error.URLError as e:
        raise ActionPlatformError(f"cannot reach {url}: {e.reason}") from e
    except (OSError, http.client.HTTPException) as e:
        raise ActionPlatformError(
            f"no answer from {url}: {str(e) or type(e).__name__}"
        ) from e


def _lines(
    url: str,
    token: str,
    timeout: float,
    client: str | None = None,
    organization: str | None = None,
) -> Iterator[str]:
    """The lines of a Server-Sent Events answer as they arrive; a stream quiet for `timeout` seconds ends."""
    headers = _headers(token, client, organization, accept="text/event-stream")
    req = urllib.request.Request(url, method="GET", headers=headers)

    try:
        with destination.urlopen(req, timeout=timeout) as res:
            for raw in res:
                yield raw.decode("utf-8", errors="replace").rstrip("\r\n")
    except urllib.error.HTTPError as e:
        raise _failure(e) from e
    except TimeoutError:
        return
    except urllib.error.URLError as e:
        raise ActionPlatformError(f"cannot reach {url}: {e.reason}") from e
    except (OSError, http.client.HTTPException) as e:
        raise ActionPlatformError(
            f"no answer from {url}: {str(e) or type(e).__name__}"
        ) from e


class Remote(
    AppsAPI,
    FeedbackAPI,
    FlowAPI,
    ConfigurationAPI,
    DeployAPI,
    CiAPI,
    ProtectionAPI,
    SecurityAPI,
    InsightsAPI,
    ObserveAPI,
    AiFixAPI,
    ChangeRunsAPI,
    ReleaseNotesAPI,
    ConnectionsAPI,
    AdoptionAPI,
    AiAPI,
    MatrixAPI,
    DirectoryAPI,
    AccessAPI,
    GithubAPI,
    JobsAPI,
    LiveAPI,
    ApprovalsAPI,
    FreezesAPI,
    ContextAPI,
    AgentSessionsAPI,
    EventsAPI,
    HubAPI,
    SecretsAPI,
):
    """The hosted platform as seen from one client. `client` names the program driving these calls (an MCP client such as Claude Code, Codex or Cursor; the CLI otherwise) so the platform can show which apps use a token."""

    def __init__(self, server: str, token: str, client: str | None = None) -> None:
        self.server = server.rstrip("/")
        self.token = token
        self.client = client or "action-platform-cli"

    @classmethod
    def from_credentials(cls, server: str | None = None) -> Remote:
        creds = load()

        if creds is None or (server and creds.server.rstrip("/") != server.rstrip("/")):
            raise ActionPlatformError(
                "not logged in: run `action-platform login "
                + (server or "https://<your-platform>")
                + "`"
            )

        return cls(creds.server, creds.token)

    def _call(
        self,
        method: str,
        path: str,
        body: dict | None = None,
        organization: str | None = None,
        timeout: float = REQUEST_SECONDS,
        **query: Any,
    ) -> Any:
        q = {k: v for k, v in query.items() if v is not None}
        url = f"{self.server}/api/v1/{path.lstrip('/')}"

        if q:
            url += "?" + urllib.parse.urlencode(q)

        return _request(
            method,
            url,
            body,
            self.token,
            timeout=timeout,
            client=self.client,
            organization=organization,
        )

    def _stream(
        self,
        path: str,
        organization: str | None = None,
        timeout: float = REQUEST_SECONDS,
        **query: Any,
    ) -> Iterator[str]:
        q = {k: v for k, v in query.items() if v is not None}
        url = f"{self.server}/api/v1/{path.lstrip('/')}"

        if q:
            url += "?" + urllib.parse.urlencode(q)

        return _lines(url, self.token, timeout, self.client, organization)

    def whoami(self) -> Me:
        return _as(
            Me,
            _request(
                "GET", f"{self.server}/api/v1/me", token=self.token, client=self.client
            )
            or {},
        )


SCOPES = ("read", "write", "release", "admin")
DEFAULT_SCOPE = "read,write,release,admin"


def parse_scope(value: str) -> list[str]:
    """`read,write` / `read write` → ordered, deduplicated, validated; `read` is always included."""
    wanted = {part for part in value.replace(",", " ").split() if part}
    unknown = sorted(wanted - set(SCOPES))

    if unknown:
        raise ActionPlatformError(
            f"unknown scope: {', '.join(unknown)} (choose from {', '.join(SCOPES)})"
        )

    wanted.add("read")

    return [s for s in SCOPES if s in wanted]


def login(
    server: str,
    open_browser: bool = True,
    echo=print,
    scope: str = DEFAULT_SCOPE,
    name: str | None = None,
) -> Credentials:
    """OAuth device flow against the web app: show a code, open the browser, poll for approval, then swap the session for a scoped bearer token."""
    server = server.rstrip("/")
    scopes = parse_scope(scope)
    start = _request(
        "POST",
        f"{server}/api/auth/device/code",
        {"client_id": CLIENT_ID, "scope": " ".join(scopes)},
    )

    user_code = start["user_code"]
    device_code = start["device_code"]
    interval = int(start.get("interval", 5))
    expires = time.monotonic() + int(start.get("expires_in", 600))
    verify = start.get("verification_uri") or f"{server}/device"

    if not verify.startswith("http"):
        verify = f"{server}{verify}"

    echo(f"Open {verify}")
    echo(f"and confirm the code: {user_code}")

    if open_browser:
        webbrowser.open(verify)

    failures = 0

    while time.monotonic() < expires:
        time.sleep(interval)

        try:
            token = _request(
                "POST",
                f"{server}/api/auth/device/token",
                {
                    "grant_type": DEVICE_GRANT,
                    "device_code": device_code,
                    "client_id": CLIENT_ID,
                },
            )
        except RemoteError as e:
            if e.code == "authorization_pending":
                continue
            if e.code == "slow_down":
                interval += 5
                continue
            if e.code == "access_denied":
                raise ActionPlatformError("login denied in the browser") from e
            if e.code == "expired_token":
                raise ActionPlatformError(
                    "the code expired before it was confirmed — run login again"
                ) from e
            raise
        except ActionPlatformError as e:
            failures += 1

            if failures > MAX_POLL_FAILURES:
                raise ActionPlatformError(
                    f"cannot reach {server} — giving up after {failures} attempts: {e}"
                ) from e

            echo(f"({e}; retrying)")
            continue

        failures = 0

        access = token.get("access_token")

        if not access:
            raise ActionPlatformError(f"unexpected token response: {token}")

        granted = (token.get("scope") or " ".join(scopes)).replace(",", " ")
        minted = _request(
            "POST",
            f"{server}/api/auth/tokens",
            {"scope": granted, "name": name or _device_name()},
            token=access,
        )
        scope = minted.get("scope")
        creds = Credentials(
            server=server,
            token=minted["token"],
            scope=(" ".join(scope) if isinstance(scope, list) else scope) or granted,
        )
        save(creds)

        return creds

    raise ActionPlatformError("login timed out — run it again")


def login_with_token(server: str, token: str) -> tuple[Credentials, Me]:
    """Keep a bearer token minted elsewhere (the web app, `action-platform-api tokens issue`) once the platform accepts it."""
    server = server.rstrip("/")
    token = token.strip()

    if len(token.split(".")) != 3:
        raise ActionPlatformError(
            "that is not an API token: copy the whole token the web app or "
            "`action-platform-api tokens issue` printed"
        )

    try:
        who = _as(
            Me, _request("GET", f"{server}/api/v1/me", token=token, client=CLIENT_ID)
        )
    except RemoteError as e:
        if e.status == 401:
            raise ActionPlatformError(
                f"{server} refused the token: it is invalid, expired or revoked"
            ) from e
        raise

    creds = Credentials(server=server, token=token, scope=" ".join(who.scope or []))
    save(creds)

    return creds, who


def _device_name() -> str:
    try:
        return f"{getpass.getuser()}@{socket.gethostname()}"
    except Exception:
        return "cli"


__all__ = [
    "CLIENT_ID",
    "DEFAULT_SCOPE",
    "DEVICE_GRANT",
    "INIT_SECONDS",
    "JOB_FINISHED",
    "JOB_POLL_SECONDS",
    "JOB_WAIT_SECONDS",
    "MAX_POLL_FAILURES",
    "REQUEST_SECONDS",
    "SCOPES",
    "TOKEN_RE",
    "Remote",
    "RemoteError",
    "login",
    "login_with_token",
    "parse_scope",
    "redact",
]
