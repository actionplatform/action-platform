"""`/api/v1/*`: the ASGI gate — reads the body, asks the planner (off the event loop) who calls and what the call becomes, rewrites the scope for `/api/*`, and queues the code-host import after a successful call."""

import json
import re
from collections.abc import Callable
from typing import Any

from starlette.concurrency import run_in_threadpool
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from action_platform.core.exception import ActionPlatformError
from app.core.errors import Refused, ServiceError
from app.schemas.common import SourceCredentials
from app.services.access.planner import Plan, Planner, Queued
from app.services.workspace.git_auth import git_auth

WEBHOOK = re.compile(r"^webhooks/[A-Za-z0-9_-]{1,64}$")
RUNTIME = re.compile(r"^runtime/secrets(/[^/]+)?$")
CONNECT_TEMPLATE = re.compile(
    r"^services/secrets/backends/[a-z0-9_-]{1,64}/connect\.yaml$"
)
PREFIX = "/api/v1/"
DEPRECATION = [(b"deprecation", b"true")]
MAX_BODY = 2 * 1024 * 1024
UPLOADS = re.compile(r"^hub/items/[^/]+/versions$")
MAX_UPLOAD = 8 * 1024 * 1024


class AccessGate:
    def __init__(
        self, app: ASGIApp, state: Any, repo_of: Callable[[str], str | None]
    ) -> None:
        self.app = app
        self.state = state
        self.repo_of = repo_of
        self.planner = Planner(state)

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or not scope["path"].startswith(PREFIX):
            await self.app(scope, receive, send)

            return

        if self.state.db is None or self.state.secrets is None:
            await self._json(
                send,
                503,
                {"detail": "no database or auth secret configured on the API"},
            )

            return

        path = scope["path"][len(PREFIX) :].strip("/")
        method = scope["method"]

        try:
            body = await self._read(receive, self._limit(method, path))
        except Refused as e:
            await self._json(send, e.status, {"detail": e.detail})

            return

        headers = {k.decode().lower(): v.decode() for k, v in scope["headers"]}

        if (method == "POST" and WEBHOOK.match(path)) or (
            method == "GET" and (RUNTIME.match(path) or CONNECT_TEMPLATE.match(path))
        ):
            await self.app(scope, self._replay(body, receive), send)

            return

        legacy = path == "apps" or path.startswith("apps/")

        try:
            caller, plan, project_path = await run_in_threadpool(
                self.planner.decide, headers, method, path, body
            )
        except Queued as e:
            if e.attached is not None:
                await run_in_threadpool(
                    self.planner.record_session,
                    e.attached,
                    None,
                    "waiting_approval" if e.approval else "queued",
                    f"job {e.job_id}",
                )

            await self._json(
                send,
                202,
                {
                    "job": e.job_id,
                    "status": "queued",
                    "poll": f"/api/v1/jobs/{e.job_id}",
                    **(
                        {
                            "approval": e.approval,
                            "message": f"waiting for approval: {e.approval}",
                        }
                        if e.approval
                        else {}
                    ),
                },
                DEPRECATION if legacy else [],
            )

            return
        except ServiceError as e:
            detail = {"code": e.code, "detail": str(e)} if e.code else str(e)
            await self._json(send, e.status, {"detail": detail})

            return
        except ActionPlatformError as e:
            await self._json(send, 400, {"detail": str(e)})

            return

        scope.setdefault("state", {})["caller"] = caller

        if plan is None:
            if project_path is not None:
                scope["path"] = PREFIX + project_path
                scope["raw_path"] = scope["path"].encode()

            await self.app(scope, self._replay(body, receive), send)

            return

        self._rewrite(scope, plan.path, plan)
        scope["state"]["nested"] = plan.nested
        scope["state"]["config_guard"] = plan.guard
        creds = SourceCredentials(**plan.credentials) if plan.credentials else None

        answer: list[bytes] | None = (
            [] if plan.target.rule.audit or plan.attached else None
        )

        with git_auth(creds):
            status = await self._pass(scope, plan.body, receive, send, answer)

        if plan.attached is not None and answer is not None and 200 <= status < 300:
            await run_in_threadpool(
                self.planner.record_session, plan.attached, b"".join(answer)
            )

        if plan.target.rule.audit and answer is not None and 200 <= status < 300:
            await run_in_threadpool(
                self.planner.audit, plan, caller, method, b"".join(answer)
            )

        if plan.target.rule.imports and 200 <= status < 300:
            await run_in_threadpool(
                self.planner.import_later, plan, caller, plan.path, method
            )

    @staticmethod
    def _rewrite(scope: Scope, path: str, plan: Plan) -> None:
        scope["path"] = "/api/" + path
        scope["raw_path"] = scope["path"].encode()
        scope["method"] = plan.method
        scope["headers"] = [
            (k, v)
            for k, v in scope["headers"]
            if k not in (b"content-length", b"content-type")
        ] + [
            (b"content-type", b"application/json"),
            (b"content-length", str(len(plan.body)).encode()),
        ]

        if plan.allowed_registry_ids is not None:
            scope["state"]["allowed_registry_ids"] = plan.allowed_registry_ids

    @staticmethod
    def _limit(method: str, path: str) -> int:
        """`MAX_UPLOAD` for a hub version upload, whose JSON carries the package in base64; `MAX_BODY` for every other call."""
        return MAX_UPLOAD if method == "POST" and UPLOADS.match(path) else MAX_BODY

    @staticmethod
    async def _read(receive: Receive, limit: int = MAX_BODY) -> bytes:
        """The body, up to `limit` — every call the gate accepts is a small JSON document."""
        chunks = []
        size = 0

        while True:
            message = await receive()
            chunk = message.get("body", b"")
            size += len(chunk)

            if size > limit:
                raise Refused(
                    413, f"request body larger than {limit // (1024 * 1024)} MB"
                )

            chunks.append(chunk)

            if not message.get("more_body"):
                break

        return b"".join(chunks)

    @staticmethod
    def _replay(body: bytes, upstream: Receive) -> Receive:
        """The body already read, then the connection itself: a streamed response hears of a disconnect only when the client leaves."""
        sent = False

        async def receive() -> Message:
            nonlocal sent

            if sent:
                return await upstream()

            sent = True

            return {"type": "http.request", "body": body, "more_body": False}

        return receive

    async def _pass(
        self,
        scope: Scope,
        body: bytes,
        receive: Receive,
        send: Send,
        answer: list[bytes] | None = None,
    ) -> int:
        status = 500

        async def sender(message: Message) -> None:
            nonlocal status

            if message["type"] == "http.response.start":
                status = message["status"]

            if answer is not None and message["type"] == "http.response.body":
                answer.append(message.get("body", b""))

            await send(message)

        await self.app(scope, self._replay(body, receive), sender)

        return status

    @staticmethod
    async def _json(
        send: Send,
        status: int,
        payload: Any,
        extra: list[tuple[bytes, bytes]] | None = None,
    ) -> None:
        data = json.dumps(payload).encode()
        await send(
            {
                "type": "http.response.start",
                "status": status,
                "headers": [
                    (b"content-type", b"application/json"),
                    (b"content-length", str(len(data)).encode()),
                    *(extra or []),
                ],
            }
        )
        await send({"type": "http.response.body", "body": data, "more_body": False})
