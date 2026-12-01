"""Where an OAuth round trip comes back to: the instance's own public URL and a path on it, never a place the caller names."""

from fastapi import HTTPException, Request

from action_platform.core.security.origin import Origin

PUBLIC_URL_MISSING = (
    "AP_PUBLIC_URL is not set: sign-in and connection callbacks are built from it"
)


def public_origin(request: Request, sent: str | None) -> str:
    """`AP_PUBLIC_URL` without its trailing slash; 422 when it is not set or when `sent` names another scheme, host or port."""
    public = (request.app.state.public_url or "").rstrip("/")
    own = Origin.parse(public)

    if own is None:
        raise HTTPException(422, PUBLIC_URL_MISSING)

    if sent and not own.matches(sent.strip()):
        raise HTTPException(
            422, f"origin must be this instance's public URL ({own.url})"
        )

    return public


def local_path(path: str | None, default: str = "/settings") -> str:
    """`path` when it is a path on this site; 422 for anything a browser would read as another host."""
    if not path:
        return default

    if (
        not path.startswith("/")
        or path.startswith("//")
        or any(c == "\\" or c.isspace() or ord(c) < 32 for c in path)
    ):
        raise HTTPException(422, "return_to must be a path on this site")

    return path
