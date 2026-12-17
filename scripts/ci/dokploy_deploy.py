"""Pin a component release on a Dokploy compose service, deploy it, check health and roll back on failure."""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from typing import Any

IMAGES = {
    "AP_IMAGE_API": "api",
    "AP_IMAGE_WORKER": "api",
    "AP_IMAGE_WEB": "web",
}
DEFAULT_IMAGE = "actionplatformio/action-platform-{name}"
VERSION = re.compile(r"^\d+\.\d+\.\d+(-rc\.\d+)?$")
ENV_LINE = re.compile(r"\s*(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*)")
REF_FIELDS = {"git": "customGitBranch", "github": "branch"}
FINISHED = {"done", "error"}
POLL_SECONDS = 10


class DeployError(Exception):
    pass


def read_env(text: str) -> dict[str, str]:
    values = {}

    for line in text.splitlines():
        match = ENV_LINE.match(line)

        if match:
            values[match.group(1)] = match.group(2).strip().strip("\"'")

    return values


def repository_of(image: str, name: str) -> str:
    last = image.rsplit("/", 1)[-1]

    if image and ":" in last:
        return image.rsplit(":", 1)[0]

    return image or DEFAULT_IMAGE.format(name=name)


def pin(env: str, component: str, version: str) -> str:
    current = read_env(env)
    wanted = {
        key: f"{repository_of(current.get(key, ''), key.removeprefix('AP_IMAGE_').lower())}:{version}"
        for key, owner in IMAGES.items()
        if owner == component
    }
    lines, seen = [], set()

    for line in env.splitlines():
        key = line.split("=", 1)[0].strip()

        if key in wanted:
            lines.append(f"{key}={wanted[key]}")
            seen.add(key)
        else:
            lines.append(line)

    lines += [f"{key}={value}" for key, value in wanted.items() if key not in seen]

    return "\n".join(lines) + "\n"


def update_of(current: dict[str, Any], env: str, ref: str | None) -> dict[str, Any]:
    update: dict[str, Any] = {
        "composeId": current["composeId"],
        "env": env,
        "autoDeploy": False,
    }
    field = REF_FIELDS.get(current.get("sourceType") or "")

    if field and ref:
        update[field] = ref

    return update


def rollback_of(current: dict[str, Any]) -> dict[str, Any]:
    field = REF_FIELDS.get(current.get("sourceType") or "")

    return update_of(
        current, current.get("env") or "", current.get(field) if field else None
    )


class Dokploy:
    def __init__(self, host: str, key: str) -> None:
        self.base = f"https://{host}/api"
        self.key = key

    def call(self, route: str, body: dict[str, Any] | None = None) -> Any:
        data = None
        headers = {"x-api-key": self.key, "accept": "application/json"}

        if body is not None:
            data = json.dumps(body).encode()
            headers["content-type"] = "application/json"

        request = urllib.request.Request(
            f"{self.base}/{route}", data=data, headers=headers
        )

        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                text = response.read().decode()
        except urllib.error.HTTPError as e:
            raise DeployError(
                f"{route}: HTTP {e.code} {e.read().decode()[:300]}"
            ) from e

        return json.loads(text) if text else None

    def one(self, compose_id: str) -> dict[str, Any]:
        found: dict[str, Any] = self.call(f"compose.one?composeId={compose_id}")

        return found

    def ship(self, update: dict[str, Any], timeout: float) -> dict[str, Any]:
        compose_id = update["composeId"]
        known = {
            d["deploymentId"] for d in self.one(compose_id).get("deployments") or ()
        }
        self.call("compose.update", update)
        self.call("compose.deploy", {"composeId": compose_id})

        return self.follow(compose_id, known, timeout)

    def follow(
        self, compose_id: str, known: set[str], timeout: float
    ) -> dict[str, Any]:
        deadline = time.monotonic() + timeout

        while time.monotonic() < deadline:
            time.sleep(POLL_SECONDS)
            deployments = self.one(compose_id).get("deployments") or []
            new = [d for d in deployments if d["deploymentId"] not in known]
            latest = max(new, key=lambda d: d.get("createdAt") or "") if new else None

            if latest and latest.get("status") in FINISHED:
                return latest

        raise DeployError(f"the deploy did not finish in {timeout:.0f}s")


def status_of(url: str) -> int:
    request = urllib.request.Request(url, headers={"accept": "*/*"})

    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            code: int = response.status
    except urllib.error.HTTPError as e:
        code = e.code
    except (urllib.error.URLError, TimeoutError):
        code = 0

    return code


def parse_checks(values: list[str]) -> list[tuple[str, int]]:
    checks = []

    for value in values:
        url, _, code = value.rpartition("=")

        if not url or not code.isdigit():
            raise DeployError(f"--health takes URL=STATUS, got {value!r}")

        checks.append((url, int(code)))

    return checks


def healthy(checks: list[tuple[str, int]], attempts: int, pause: float) -> list[str]:
    failed: list[str] = []

    for _ in range(attempts):
        failed = [
            f"{url} answered {got}, wanted {want}"
            for url, want in checks
            if (got := status_of(url)) != want
        ]

        if not failed:
            return []

        time.sleep(pause)

    return failed


def parse(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", required=True)
    parser.add_argument("--compose-id", required=True)
    parser.add_argument("--component", required=True, choices=("api", "web"))
    parser.add_argument("--version", required=True)
    parser.add_argument("--key-env", default="DOKPLOY_API_KEY")
    parser.add_argument(
        "--health", action="append", default=[], help="URL=STATUS, repeatable"
    )
    parser.add_argument("--attempts", type=int, default=30)
    parser.add_argument("--pause", type=float, default=10)
    parser.add_argument("--timeout", type=float, default=900)

    return parser.parse_args(argv)


def run(args: argparse.Namespace) -> int:
    if not VERSION.match(args.version):
        raise DeployError(f"version {args.version!r} is not X.Y.Z or X.Y.Z-rc.N")

    key = os.environ.get(args.key_env)

    if not key:
        raise DeployError(f"{args.key_env} is not set")

    checks = parse_checks(args.health)
    dokploy = Dokploy(args.host, key)
    current = dokploy.one(args.compose_id)
    tag = f"{args.component}/v{args.version}"
    ref = tag if args.component == "api" else None
    env = pin(current.get("env") or "", args.component, args.version)
    print(f"deploying {tag} on {args.host}")
    problems = []

    try:
        deployment = dokploy.ship(update_of(current, env, ref), args.timeout)
    except DeployError as e:
        deployment = {"status": "error", "errorMessage": str(e)}

    if deployment.get("status") != "done":
        problems.append(
            f"deploy failed: {deployment.get('errorMessage') or 'no error message'}"
        )
    else:
        problems = healthy(checks, args.attempts, args.pause)

    if not problems:
        print(f"{tag} live and healthy on {args.host}")

        return 0

    for problem in problems:
        print(f"::error::{args.host}: {problem}", file=sys.stderr)

    print(f"rolling {args.host} back to the previous release")
    back = dokploy.ship(rollback_of(current), args.timeout)

    if back.get("status") != "done" or healthy(checks, args.attempts, args.pause):
        print(f"::error::{args.host}: rollback failed, fix it by hand", file=sys.stderr)

    return 1


def main(argv: list[str] | None = None) -> int:
    try:
        return run(parse(argv))
    except DeployError as e:
        print(f"::error::{e}", file=sys.stderr)

        return 1


if __name__ == "__main__":
    sys.exit(main())
