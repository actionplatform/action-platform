"""A hosted platform faked at the transport: one app, its deploys and releases, and the answers a freeze, an approval policy or an outage give."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from action_platform.core.exception import ActionPlatformError
from action_platform.remote import client
from action_platform.remote.client import RemoteError
from tests.support import TempCase, git, repo_with_origin

SERVER = "https://p.example"
APPS = [{"id": "r1", "name": "orders", "url": "https://github.com/acme/orders.git"}]
PROJECTS = [
    {
        "id": "p1",
        "name": "Shop",
        "slug": "shop",
        "apps": [{"id": "d1", "name": "orders", "registry_id": "r1"}],
    }
]
DEPLOYMENTS = {
    "targets": [],
    "deployments": [
        {
            "id": "x2",
            "target": "web",
            "kind": "docker",
            "stage": "prod",
            "version": "1.3.0",
            "status": "verified",
            "executor": "platform",
            "finished_at": "2026-09-02",
        },
        {
            "id": "x1",
            "target": "web",
            "kind": "docker",
            "stage": "prod",
            "version": "1.2.0",
            "status": "verified",
            "executor": "platform",
            "finished_at": "2026-09-01",
        },
    ],
}
SHIPPED = [{"target": "web", "ok": True, "version": "1.3.0", "url": "https://w"}]
PREVIEW = {
    "current": "1.3.0",
    "next": "1.4.0",
    "changelog": "## 1.4.0",
    "branch": "main",
    "dry_run": True,
    "steps": ["tag v1.4.0"],
}
FROZEN = "scope.freeze: Weekend holds deploys to prod until Mon 08:00 (UTC)"


class PlatformCase(TempCase):
    """A checkout at `self.repo` whose origin is the app `orders`; `self.mode` picks how the platform answers a deploy, release or tear-down that runs: `run`, `approval`, `frozen`, `forbidden`, `failed` or `down`."""

    def setUp(self) -> None:
        super().setUp()
        self.repo = repo_with_origin(self.tmp_path)
        git(self.repo, "remote", "set-url", "origin", APPS[0]["url"])
        self.calls: list[tuple[str, str, Any]] = []
        self.mode = "run"
        self.apps: Any = APPS
        self.known: Any = {"known": False}
        self.local: list[str] = []
        self.patch(client, "_request", self.fake_request)
        self.patch(client.time, "sleep", lambda s: None)

    def login(self) -> None:
        self.setenv("AP_SERVER", SERVER)
        self.setenv("AP_TOKEN", "tok")

    def sent(self, suffix: str) -> list[Any]:
        return [
            body
            for method, url, body in self.calls
            if method == "POST" and url.endswith(suffix)
        ]

    def fake_request(self, method, url, body=None, token=None, **kwargs) -> Any:
        self.calls.append((method, url, body))
        path = url.split("?")[0]

        if path.endswith("/projects/-/apps"):
            if isinstance(self.apps, Exception):
                raise self.apps

            return self.apps

        if path.endswith("/repositories/known"):
            if isinstance(self.known, Exception):
                raise self.known

            return self.known

        if path.endswith("/projects"):
            return PROJECTS

        if path.endswith("/deployments"):
            return DEPLOYMENTS

        if path.endswith("/jobs/j1"):
            return self.job()

        if path.endswith("/destroy"):
            return self.tear_down(path)

        if path.endswith("/deploy") or path.endswith("/release"):
            return self.run_action(path, body or {})

        raise AssertionError(f"unexpected call {method} {url}")

    def job(self) -> dict:
        if self.sent("/destroy"):
            scope = self.sent("/destroy")[0] or {}

            return {
                "id": "j1",
                "kind": "destroy_scope",
                "status": "done",
                "result": {"scope": "prod", "target": scope.get("target")},
            }

        kind = "release" if self.sent("/release") else "deploy"
        result = {**PREVIEW, "dry_run": False} if kind == "release" else SHIPPED

        return {"id": "j1", "kind": kind, "status": "done", "result": result}

    def tear_down(self, path: str) -> Any:
        if self.mode == "down":
            raise ActionPlatformError(f"cannot reach {path}: refused")

        if self.mode == "frozen":
            raise RemoteError(409, FROZEN, "frozen")

        if self.mode == "forbidden":
            raise RemoteError(
                403, "your role on this project (deployer) lacks project.manage"
            )

        if self.mode == "failed":
            raise RemoteError(502, "the worker is gone")

        return {"job": "j1", "poll": "/api/v1/jobs/j1", "status": "queued"}

    def run_action(self, path: str, body: dict) -> Any:
        if self.mode == "down":
            raise ActionPlatformError(f"cannot reach {path}: refused")

        if (
            self.mode == "frozen"
            and path.endswith("/deploy")
            and not body.get("reason")
        ):
            raise RemoteError(409, FROZEN, "frozen")

        if body["dry_run"]:
            return PREVIEW if path.endswith("/release") else SHIPPED

        queued = {"job": "j1", "poll": "/api/v1/jobs/j1", "status": "queued"}

        if self.mode in ("approval", "frozen"):
            return {**queued, "approval": "a1", "message": "waiting for approval: a1"}

        return queued


def at(case: TempCase, root: Path) -> None:
    case.patch(Path, "cwd", classmethod(lambda cls: root))
