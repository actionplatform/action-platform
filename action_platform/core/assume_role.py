"""The answer to an AWS refusal to assume a role with the platform's token: which subject was not trusted by which role, and where to fix it."""

from __future__ import annotations

import base64
import json
import re
from collections.abc import Callable
from dataclasses import replace
from typing import TypeVar

from action_platform.core.context import Check, Context, DeployResult
from action_platform.core.exception import ActionPlatformError

AUDIENCE = "sts.amazonaws.com"
CONNECT_PATH = "/connect/deploy"
ACCOUNT = re.compile(r"\d{12}")
ROLE = re.compile(r"arn:aws:iam::\d{12}:role/[\w+=,.@/-]+")
ROLE_ENV = "AP_AWS_LAMBDA_ROLE_ARN"
DEPLOY_ROLE = "role/action-platform/ActionPlatformDeploy"
T = TypeVar("T")


def denied(text: str) -> bool:
    lowered = text.lower()

    return "assumerolewithwebidentity" in lowered and (
        "accessdenied" in lowered or "not authorized" in lowered
    )


def subject_of(token: str | None) -> str:
    if not token:
        return ""

    try:
        body = token.split(".")[1]
        payload = json.loads(base64.urlsafe_b64decode(body + "=" * (-len(body) % 4)))
    except (IndexError, ValueError):
        return ""

    return str(payload.get("sub") or "")


def slug_of(subject: str) -> str:
    parts = subject.split(":")

    return parts[1] if len(parts) > 1 and parts[0] == "org" else ""


def connect_page(public_url: str = "") -> str:
    base = public_url.rstrip("/")

    return f"{base}{CONNECT_PATH}" if base else f"Connect > Deploy ({CONNECT_PATH})"


def explain(text: str, subject: str = "", role: str = "", public_url: str = "") -> str:
    """`text` as it is unless AWS denied the assume; then what to change."""
    if not denied(text):
        return text

    slug = slug_of(subject)
    page = connect_page(public_url)
    target = role or "the deploy role"

    if not slug:
        return (
            f"the platform's token is not trusted by {target}; add this organization "
            f"to the connect stack's Organizations. Connect page: {page}"
        )

    return (
        f"the token's sub org:{slug}:… is not trusted by {target}; "
        f"add {slug} to the connect stack's Organizations. Connect page: {page}"
    )


def role_in(text: str, env: dict[str, str]) -> str:
    found = ROLE.search(text)

    if found:
        return found.group(0)

    configured = (env.get(ROLE_ENV) or "").strip()

    if ACCOUNT.fullmatch(configured):
        return f"arn:aws:iam::{configured}:{DEPLOY_ROLE}"

    return configured if ROLE.fullmatch(configured) else ""


def explain_in(ctx: Context, text: str) -> str:
    if not denied(text):
        return text

    try:
        token = ctx.identity_token(AUDIENCE)
    except Exception:
        token = None

    return explain(
        text,
        subject_of(token),
        role_in(text, ctx.env),
        ctx.env.get("AP_PUBLIC_URL", ""),
    )


def explained_check(ctx: Context, check: Check) -> Check:
    if check.ok or not denied(check.detail):
        return check

    return replace(check, detail=explain_in(ctx, check.detail))


def explained_result(ctx: Context, result: DeployResult) -> DeployResult:
    if result.ok or not result.error or not denied(result.error):
        return result

    return replace(result, error=explain_in(ctx, result.error))


def explaining(ctx: Context, run: Callable[[], T]) -> T:
    """`run()`, with an AWS refusal raised from it carrying the explanation."""
    try:
        return run()
    except ActionPlatformError as e:
        text = str(e)

        if not denied(text):
            raise

        raise type(e)(explain_in(ctx, text)) from e
