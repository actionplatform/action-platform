import threading
import time
from collections import deque


class RateLimiter:
    """Sliding window per key, in memory: one process, one counter — enough to slow a password guesser behind the web app."""

    def __init__(self, limit: int, window: float) -> None:
        self.limit = limit
        self.window = window
        self.hits: dict[str, deque[float]] = {}
        self.lock = threading.Lock()

    def allow(self, key: str) -> bool:
        moment = time.monotonic()

        with self.lock:
            hits = self.hits.setdefault(key, deque())

            while hits and moment - hits[0] > self.window:
                hits.popleft()

            if len(hits) >= self.limit:
                return False

            hits.append(moment)

            if len(self.hits) > 10000:
                for stale in [
                    k
                    for k, v in self.hits.items()
                    if not v or moment - v[-1] > self.window
                ]:
                    self.hits.pop(stale, None)

            return True


class Lockout:
    """Failed attempts per key, in memory like `RateLimiter`: `limit` failures within `window` seconds shut the key for `cooldown` seconds."""

    def __init__(self, limit: int, window: float, cooldown: float) -> None:
        self.limit = limit
        self.window = window
        self.cooldown = cooldown
        self.failures: dict[str, deque[float]] = {}
        self.until: dict[str, float] = {}
        self.lock = threading.Lock()

    def locked(self, key: str) -> bool:
        moment = time.monotonic()

        with self.lock:
            until = self.until.get(key)

            if until is None:
                return False

            if moment < until:
                return True

            self.until.pop(key, None)

            return False

    def fail(self, key: str) -> None:
        moment = time.monotonic()

        with self.lock:
            failures = self.failures.setdefault(key, deque())

            while failures and moment - failures[0] > self.window:
                failures.popleft()

            failures.append(moment)

            if len(failures) >= self.limit:
                self.until[key] = moment + self.cooldown
                self.failures.pop(key, None)

            if len(self.failures) > 10000:
                self._forget_stale(moment)

    def succeed(self, key: str) -> None:
        with self.lock:
            self.failures.pop(key, None)

    def reset(self) -> None:
        with self.lock:
            self.failures.clear()
            self.until.clear()

    def _forget_stale(self, moment: float) -> None:
        for stale in [
            k for k, v in self.failures.items() if not v or moment - v[-1] > self.window
        ]:
            self.failures.pop(stale, None)

        for expired in [k for k, v in self.until.items() if moment >= v]:
            self.until.pop(expired, None)
