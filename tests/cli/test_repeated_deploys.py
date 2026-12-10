from __future__ import annotations

import gc
import json
import multiprocessing
import os
import sys
import threading
import tracemalloc
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest
from typer.testing import CliRunner

from action_platform.cli.commands import deploy as deploy_cmd
from action_platform.cli.setup import app
from action_platform.core.context import DeployResult
from action_platform.remote.client import Remote

pytestmark = pytest.mark.skipif(
    sys.platform == "win32", reason="counts open descriptors through /dev/fd"
)

RUNS = 12
WARMUP = 3
GROWTH_BYTES = 512 * 1024


class Link:
    server = "https://p.example"

    def deploy(self, stage, dry_run, version, target, reason, gates):
        return [
            DeployResult(target=f"web-{i}", ok=True, version="1.4.0") for i in range(50)
        ]


class Answers(BaseHTTPRequestHandler):
    def log_message(self, *args) -> None:
        pass

    def do_POST(self) -> None:
        self.rfile.read(int(self.headers.get("content-length") or 0))
        body = json.dumps(
            [{"target": f"web-{i}", "ok": True, "version": "1.4.0"} for i in range(50)]
        ).encode()
        self.send_response(200)
        self.send_header("content-type", "application/json")
        self.send_header("content-length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def descriptors() -> int:
    return len(os.listdir("/dev/fd"))


def footprint() -> tuple[int, int, int]:
    gc.collect()

    return (
        descriptors(),
        threading.active_count(),
        len(multiprocessing.active_children()),
    )


def repeat(call) -> tuple[tuple[int, int, int], int]:
    tracemalloc.start()

    try:
        for _ in range(WARMUP):
            call()

        before, started = footprint(), tracemalloc.get_traced_memory()[0]

        for _ in range(RUNS):
            call()

        after, ended = footprint(), tracemalloc.get_traced_memory()[0]
    finally:
        tracemalloc.stop()

    assert after == before, f"left behind: {before} -> {after}"

    return after, ended - started


def test_consecutive_dry_run_deploys_leave_nothing_behind(monkeypatch):
    monkeypatch.setattr(deploy_cmd, "resolve", lambda cwd, app_: Link())
    runner = CliRunner()

    def deploy() -> None:
        result = runner.invoke(app, ["deployments", "create", "--scope", "prod"])

        assert result.exit_code == 0, result.output

    _, growth = repeat(deploy)

    assert growth < GROWTH_BYTES


def test_the_remote_client_closes_every_connection_it_opens():
    server = ThreadingHTTPServer(("127.0.0.1", 0), Answers)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()

    try:
        remote = Remote(f"http://127.0.0.1:{server.server_port}", "token")

        def ask() -> None:
            answer = remote.deploy("a1", dry_run=True)

            assert len(answer) == 50

        ask()
        _, growth = repeat(ask)
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)

    assert growth < GROWTH_BYTES
