"""Is a scope healthy now: a GET against the URL its health check declares, read as healthy, degraded or down."""

from __future__ import annotations

import time
import urllib.error
import urllib.request
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any

from action_platform.core.exception import ProviderError
from action_platform.core.security import destination
from app.core.db.database import Database
from app.core.shared.clock import now
from app.repositories.scopes import ScopeHealthStore
from app.services.jobs.kinds import Kind
from app.services.jobs.queue import SCHEDULED

HEALTHY, DEGRADED, DOWN, UNKNOWN = "healthy", "degraded", "down", "unknown"
TIMEOUT = 10
SLOW_MS = 3000
SWEEP_EVERY = timedelta(minutes=5)
PARALLEL = 8
USER_AGENT = "action-platform-health"


@dataclass(frozen=True)
class Probe:
    state: str
    status_code: int | None = None
    latency_ms: int | None = None
    detail: str | None = None


def state_of(status_code: int | None, latency_ms: int | None) -> str:
    """No answer or a 5xx is down; a 4xx, or a success slower than SLOW_MS, is degraded; any other success is healthy."""
    if status_code is None or status_code >= 500:
        return DOWN

    if status_code >= 400:
        return DEGRADED

    if latency_ms is not None and latency_ms > SLOW_MS:
        return DEGRADED

    return HEALTHY


def probe(url: str, timeout: float = TIMEOUT) -> Probe:
    """One GET of `url`: what answered and how fast; an address the network policy refuses or a failed connection is down."""
    request = urllib.request.Request(
        url, headers={"accept": "*/*", "user-agent": USER_AGENT}
    )
    started = time.monotonic()

    try:
        with destination.urlopen(request, timeout=timeout) as response:
            status = int(response.status)
    except urllib.error.HTTPError as e:
        status = e.code
    except urllib.error.URLError as e:
        return Probe(DOWN, detail=f"cannot reach the host: {e.reason}"[:300])
    except (ProviderError, OSError, ValueError) as e:
        return Probe(DOWN, detail=str(e)[:300] or type(e).__name__)

    latency = int((time.monotonic() - started) * 1000)
    state = state_of(status, latency)

    return Probe(state, status, latency, _detail(state, status, latency))


def _detail(state: str, status: int, latency: int) -> str | None:
    if state == HEALTHY:
        return None

    if latency > SLOW_MS and status < 400:
        return f"answered {status} in {latency} ms"

    return f"answered {status}"


class HealthSweep:
    """Every few minutes each scope with a health check is probed and its latest result kept; the sweep schedules the next round."""

    def __init__(
        self,
        database: Database,
        queue: Any,
        probe_url: Callable[[str], Probe] = probe,
    ) -> None:
        self.database = database
        self.queue = queue
        self.probe_url = probe_url

    def schedule(self, after: timedelta = SWEEP_EVERY) -> None:
        self.queue.enqueue_next(Kind.HEALTH_SWEEP, after, SCHEDULED)

    def run(self) -> dict[str, int]:
        self.schedule()

        with self.database.session() as s:
            targets = [
                (row.id, row.health_url or "") for row in ScopeHealthStore(s).probed()
            ]

        if not targets:
            return {"probed": 0, "down": 0}

        with ThreadPoolExecutor(max_workers=min(PARALLEL, len(targets))) as pool:
            results = list(pool.map(self._probe, targets))

        kept = 0

        with self.database.session() as s:
            store = ScopeHealthStore(s)

            for scope_id, url, result, at in results:
                if store.declares(scope_id, url):
                    store.record(
                        scope_id,
                        result.state,
                        result.status_code,
                        result.latency_ms,
                        result.detail,
                        at,
                    )
                    kept += 1

            s.commit()

        return {
            "probed": kept,
            "down": sum(1 for _, _, result, _ in results if result.state == DOWN),
        }

    def _probe(self, target: tuple[str, str]) -> tuple[str, str, Probe, datetime]:
        scope_id, url = target

        try:
            result = self.probe_url(url)
        except Exception as e:
            result = Probe(DOWN, detail=f"the probe failed: {e}"[:300])

        return scope_id, url, result, now()
