"""GitHub Actions CIRunner provider: workflow runs of a repository, with the source host's token.

`job` is a workflow file name (`ci.yml`) or empty for every workflow.
"""

from __future__ import annotations

import re
import urllib.error
import urllib.request
from datetime import datetime
from typing import Any
from urllib.parse import quote

from action_platform.abc.ci_runner import LOG_WINDOW, Check, CIRunner, LogChunk, Stage
from action_platform.core import rest
from action_platform.core.context import Run, RunRef
from action_platform.core.exception import ProviderError
from action_platform.core.security import destination

MAX_JOB_LOG = 32 * 1024 * 1024
READ_CHUNK = 1024 * 1024
FAILED_JOBS = ("failure", "timed_out", "startup_failure", "action_required")
JOB_OF_URL = re.compile(r"/actions/runs/(\d+)(?:/job/(\d+))?")

STATUSES = {
    "queued": "queued",
    "waiting": "queued",
    "pending": "queued",
    "requested": "queued",
    "in_progress": "running",
}

CONCLUSIONS = {
    "success": "success",
    "failure": "failure",
    "timed_out": "failure",
    "startup_failure": "failure",
    "action_required": "failure",
    "neutral": "unstable",
    "cancelled": "aborted",
    "skipped": "aborted",
    "stale": "aborted",
}


def _last(stream: Any, keep: int) -> bytes:
    """The last `keep` bytes of a response, read in chunks."""
    data = bytearray()

    while chunk := stream.read(READ_CHUNK):
        data += chunk

        if len(data) > keep:
            del data[: len(data) - keep]

    return bytes(data)


def _utc(value: str | None) -> datetime | None:
    return datetime.fromisoformat(value.replace("Z", "+00:00")) if value else None


class CIGithubActions(CIRunner):
    """
    Args:
        repo (str): "owner/name".
        token (str): the source host's token.
        base_url (str | None): API root for GitHub Enterprise, e.g. https://ghe.example.com/api/v3.
    """

    name = "github_actions"
    embedded = True

    def __init__(
        self, repo: str, token: str | None = None, base_url: str | None = None
    ) -> None:
        if not repo:
            raise ProviderError("github_actions needs a repository")

        self.repo = repo
        self.token = token
        self.api = (base_url or "https://api.github.com").rstrip("/")

    def _headers(self) -> dict[str, str]:
        headers = {"x-github-api-version": "2022-11-28"}

        if self.token:
            headers["authorization"] = f"Bearer {self.token}"

        return headers

    def test(self) -> None:
        rest.call("GET", f"{self.api}/repos/{self.repo}", self._headers())

    def runs(self, job: str, limit: int = 50) -> list[Run]:
        base = f"{self.api}/repos/{self.repo}/actions"
        url = (
            f"{base}/workflows/{quote(job, safe='')}/runs" if job else f"{base}/runs"
        ) + f"?per_page={min(int(limit), 100)}"
        payload = rest.call("GET", url, self._headers()) or {}

        return [self._run(r) for r in payload.get("workflow_runs") or []]

    def run(self, job: str, number: int) -> Run:
        url = f"{self.api}/repos/{self.repo}/actions/runs/{int(number)}"

        return self._run(rest.call("GET", url, self._headers()) or {})

    @staticmethod
    def _run(item: dict) -> Run:
        if item.get("status") == "completed":
            status = CONCLUSIONS.get(item.get("conclusion") or "", "unknown")
        else:
            status = STATUSES.get(item.get("status") or "", "unknown")

        started = _utc(item.get("run_started_at") or item.get("created_at"))
        updated = _utc(item.get("updated_at"))
        duration = (
            int((updated - started).total_seconds() * 1000)
            if started and updated and status not in ("queued", "running")
            else None
        )

        return Run(
            number=int(item["id"]),
            status=status,
            url=item.get("html_url"),
            branch=item.get("head_branch"),
            sha=item.get("head_sha"),
            trigger=item.get("event"),
            started_at=started,
            duration_ms=duration,
            name=item.get("name"),
        )

    def _state(self, item: dict) -> str:
        if item.get("status") == "completed":
            return CONCLUSIONS.get(item.get("conclusion") or "", "unknown")

        return STATUSES.get(item.get("status") or "", "unknown")

    def _jobs(self, number: int) -> list[dict]:
        url = (
            f"{self.api}/repos/{self.repo}/actions/runs/{int(number)}/jobs?per_page=100"
        )

        return (rest.call("GET", url, self._headers()) or {}).get("jobs") or []

    def stages(self, job: str, number: int) -> list[Stage]:
        stages = []

        for item in self._jobs(number):
            started = _utc(item.get("started_at"))
            ended = _utc(item.get("completed_at"))
            duration = (
                int((ended - started).total_seconds() * 1000)
                if started and ended
                else None
            )
            stages.append(
                Stage(
                    id=str(item["id"]),
                    name=str(item.get("name") or item["id"]),
                    status=self._state(item),
                    started_at=started,
                    duration_ms=duration,
                )
            )

        return stages

    def _job_log(self, job_id: str) -> bytes:
        request = urllib.request.Request(
            f"{self.api}/repos/{self.repo}/actions/jobs/{int(job_id)}/logs",
            headers={"user-agent": "action-platform", **self._headers()},
        )

        try:
            with destination.urlopen(request, timeout=60) as res:
                return _last(res, MAX_JOB_LOG)
        except urllib.error.HTTPError as e:
            raise ProviderError(
                f"GET job {job_id} log → {e.code}: the log is gone or the run is still writing it"
            ) from e
        except urllib.error.URLError as e:
            raise ProviderError(f"cannot reach {self.api}: {e.reason}") from e

    def _run_log(self, number: int) -> bytes:
        jobs = self._jobs(number)
        failed = [j for j in jobs if j.get("conclusion") in FAILED_JOBS]
        parts = []

        for item in failed or jobs:
            body = self._job_log(str(item["id"]))
            parts.append(f"==> {item.get('name')} <==\n".encode() + body)

        return b"\n".join(parts)

    def _log_data(self, number: int, node: str | None) -> bytes:
        return self._job_log(node) if node else self._run_log(number)

    def log_size(self, job: str, number: int, node: str | None = None) -> int:
        return len(self._log_data(number, node))

    def log_tail(
        self,
        job: str,
        number: int,
        node: str | None = None,
        limit: int | None = None,
    ) -> LogChunk:
        """The last window of the log, cut from one download, from its first whole line."""
        data = self._log_data(number, node)
        size = len(data)
        start = max(0, size - max(1, int(limit or LOG_WINDOW)))

        if start:
            cut = data.find(b"\n", start)

            if cut != -1 and cut + 1 < size:
                start = cut + 1

        return LogChunk(
            text=data[start:].decode("utf-8", errors="replace"),
            next_start=size,
            more=False,
            start=start,
            size=size,
        )

    def log(
        self,
        job: str,
        number: int,
        start: int = 0,
        node: str | None = None,
        limit: int | None = None,
    ) -> LogChunk:
        data = self._log_data(number, node)
        limit = max(1, int(limit or LOG_WINDOW))
        start = max(0, int(start))
        end = min(len(data), start + limit)

        if end < len(data) and b"\n" in data[start:end]:
            end = start + data[start:end].rfind(b"\n") + 1

        return LogChunk(
            text=data[start:end].decode("utf-8", errors="replace"),
            next_start=end,
            more=end < len(data),
        )

    def checks(self, ref: str) -> list[Check]:
        ref = str(ref).strip()

        if not ref:
            raise ProviderError("name a branch, a commit sha or a pull request number")

        if ref.isdigit():
            pull = rest.call(
                "GET", f"{self.api}/repos/{self.repo}/pulls/{ref}", self._headers()
            )
            ref = ((pull or {}).get("head") or {}).get("sha") or ""

        url = f"{self.api}/repos/{self.repo}/commits/{quote(ref, safe='')}/check-runs?per_page=100"
        found = (rest.call("GET", url, self._headers()) or {}).get("check_runs") or []
        checks = []

        for item in found:
            ids = JOB_OF_URL.search(item.get("details_url") or "")
            started = _utc(item.get("started_at"))
            ended = _utc(item.get("completed_at"))
            checks.append(
                Check(
                    name=str(item.get("name") or ""),
                    status=self._state(item),
                    url=item.get("html_url"),
                    run=int(ids.group(1)) if ids else None,
                    job=ids.group(2) if ids else None,
                    started_at=started,
                    duration_ms=int((ended - started).total_seconds() * 1000)
                    if started and ended
                    else None,
                )
            )

        return checks

    def cancel(self, job: str, number: int) -> None:
        rest.call(
            "POST",
            f"{self.api}/repos/{self.repo}/actions/runs/{int(number)}/cancel",
            self._headers(),
            ok=(200, 202),
        )

    def retry(self, job: str, number: int) -> RunRef:
        rest.call(
            "POST",
            f"{self.api}/repos/{self.repo}/actions/runs/{int(number)}/rerun",
            self._headers(),
            ok=(200, 201),
        )

        return RunRef(
            id=str(int(number)),
            url=f"https://github.com/{self.repo}/actions/runs/{int(number)}",
        )

    def start(self, job: str, ref: str, params: dict | None = None) -> RunRef:
        if not job:
            raise ProviderError(
                "GitHub Actions starts one workflow: name the file, e.g. ci.yml"
            )

        rest.call(
            "POST",
            f"{self.api}/repos/{self.repo}/actions/workflows/{quote(job, safe='')}/dispatches",
            self._headers(),
            {"ref": ref, "inputs": params or {}},
        )

        return RunRef(
            id=f"{job}@{ref}",
            url=f"https://github.com/{self.repo}/actions/workflows/{job}",
        )
