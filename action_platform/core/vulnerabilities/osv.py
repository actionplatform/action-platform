"""OSV.dev: which known vulnerabilities affect a list of packages (`POST /v1/querybatch`) and each one's record (`GET /v1/vulns/{id}`)."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Any
from urllib.parse import quote

from action_platform.core import rest
from action_platform.core.vulnerabilities.packages import Package

API = "https://api.osv.dev"
BATCH = 1000
PAGES = 10

Call = Callable[..., Any]


@dataclass(frozen=True)
class Hit:
    id: str
    modified: str | None


class OsvClient:
    def __init__(self, base: str = API, call: Call | None = None) -> None:
        self.base = base.rstrip("/")
        self.call = call or rest.call

    def _send(self, method: str, url: str, body: dict | None = None) -> Any:
        with rest.transport():
            return self.call(method, url, {}, body)

    def query(self, packages: Sequence[Package]) -> list[list[Hit]]:
        """For each package, in order, the vulnerabilities OSV knows for its version."""
        out: list[list[Hit]] = [[] for _ in packages]

        for start in range(0, len(packages), BATCH):
            chunk = list(packages[start : start + BATCH])
            queries = [_query(p) for p in chunk]
            data = self._send(
                "POST", f"{self.base}/v1/querybatch", {"queries": queries}
            )

            for offset, result in enumerate((data or {}).get("results") or []):
                if offset >= len(chunk):
                    break

                index = start + offset
                out[index] += _hits(result)
                token = (result or {}).get("next_page_token")
                pages = 0

                while token and pages < PAGES:
                    pages += 1
                    more = self._send(
                        "POST",
                        f"{self.base}/v1/querybatch",
                        {"queries": [{**queries[offset], "page_token": token}]},
                    )
                    rows = (more or {}).get("results") or [{}]
                    out[index] += _hits(rows[0])
                    token = (rows[0] or {}).get("next_page_token")

        return out

    def vuln(self, id: str) -> dict[str, Any]:
        data = self._send("GET", f"{self.base}/v1/vulns/{quote(id, safe='')}")

        return data if isinstance(data, dict) else {}


def _query(pkg: Package) -> dict[str, Any]:
    return {
        "package": {"name": pkg.name, "ecosystem": pkg.ecosystem},
        "version": pkg.version,
    }


def _hits(result: dict[str, Any] | None) -> list[Hit]:
    return [
        Hit(str(v["id"]), v.get("modified"))
        for v in (result or {}).get("vulns") or []
        if v.get("id")
    ]
