"""CIRunner ABC and the read-only shapes it answers in: a run's stages, a chunk of its log, its tests and artifacts, the queue and the executors."""

from __future__ import annotations

from abc import ABC
from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field, replace
from datetime import datetime
from typing import TYPE_CHECKING

from action_platform.core.context import Cause, Change

if TYPE_CHECKING:
    from action_platform.core.context import Context, Run, RunRef, RunResult


@dataclass(frozen=True)
class Stage:
    """One stage of a run, or one parallel branch of it (`parent_id` names the stage it runs under)."""

    id: str
    name: str
    status: str
    started_at: datetime | None = None
    duration_ms: int | None = None
    parent_id: str | None = None

    def as_tuple(self) -> tuple[str, str]:
        return (self.name, self.status)


@dataclass(frozen=True)
class Check:
    """One check of a commit or pull request: `run` and `job` say where its log is read when the CI keeps one."""

    name: str
    status: str
    url: str | None = None
    run: int | None = None
    job: str | None = None
    started_at: datetime | None = None
    duration_ms: int | None = None


@dataclass(frozen=True)
class LogChunk:
    """Log text from offset `start` on: `next_start` is where the next read resumes, `more` whether the run is still writing; `size` is the log's length when the read learnt it."""

    text: str
    next_start: int
    more: bool = False
    start: int = 0
    size: int | None = None


@dataclass(frozen=True)
class TestFailure:
    __test__ = False

    name: str
    class_name: str = ""
    message: str = ""
    stack: str = ""


@dataclass(frozen=True)
class TestReport:
    __test__ = False

    total: int
    failed: int
    skipped: int = 0
    failures: list[TestFailure] = field(default_factory=list)

    @property
    def passed(self) -> int:
        return self.total - self.failed - self.skipped


@dataclass(frozen=True)
class Artifact:
    path: str
    size: int | None = None


@dataclass(frozen=True)
class QueueItem:
    """A run waiting to start: the job, since when and why it waits."""

    job: str
    since: datetime | None = None
    why: str | None = None


@dataclass(frozen=True)
class Executor:
    """A slot a run executes on; `job` and `number` say what it runs while `busy`."""

    node: str
    busy: bool
    job: str | None = None
    number: int | None = None


@dataclass(frozen=True)
class PendingInput:
    """A run paused on a question to a person."""

    id: str
    message: str


LOG_WINDOW = 256 * 1024


def stage_tuples(stages: Iterable[Stage | tuple[str, str]]) -> list[tuple[str, str]]:
    """`(name, status)` for each stage, whether the runner answered `Stage`s or the earlier tuples."""
    return [s.as_tuple() if isinstance(s, Stage) else (s[0], s[1]) for s in stages]


class CIRunner(ABC):
    """A CI system: what it ran for a job, and — where the provider supports it — starting a run, waiting for it and reading its logs, stages, tests, artifacts, queue and executors.

    `embedded` runners live inside the source host (GitHub Actions, GitLab CI) and authenticate with its token; the others are servers of their own, brought by a plugin, with their own credentials. Every read raises NotImplementedError when the CI cannot answer it.
    """

    name: str
    embedded: bool = False

    def test(self) -> None:
        """Reach the server with the credentials; raise ProviderError when it refuses."""
        raise NotImplementedError(f"{self.name} cannot be tested")

    def runs(self, job: str, limit: int = 50) -> list[Run]:
        """The latest runs of `job`, newest first."""
        raise NotImplementedError(f"{self.name} cannot list runs")

    def run(self, job: str, number: int) -> Run:
        """One run of `job`, with its parameters, causes and changes where the CI records them."""
        raise NotImplementedError(f"{self.name} cannot read a run")

    def trigger(self, ctx: Context, job: str, params: dict) -> RunRef:
        """Enqueue pipeline run."""
        raise NotImplementedError(f"{self.name} cannot trigger runs")

    def start(self, job: str, ref: str, params: dict | None = None) -> RunRef:
        """Start a run of `job` on `ref` (a branch or tag) from outside a release — what Run CI on an app's Overview does."""
        raise NotImplementedError(f"{self.name} cannot start runs")

    def cancel(self, job: str, number: int) -> None:
        """Ask the CI to stop run `number` of `job`."""
        raise NotImplementedError(f"{self.name} cannot cancel runs")

    def retry(self, job: str, number: int) -> RunRef:
        """Run `number` of `job` again; the reference is the run that answers, which on some CI systems is the same number."""
        raise NotImplementedError(f"{self.name} cannot retry runs")

    def run_of(self, job: str, ref: RunRef) -> Run | None:
        """The run a `start` became, once the server has given it a number; None while it waits. NotImplementedError when the server cannot tell, and the run is looked for among the job's runs."""
        raise NotImplementedError(f"{self.name} cannot follow a started run")

    def stages(self, job: str, number: int) -> list[Stage]:
        """The stages of one run, parallel branches included, in order; `stage_tuples` gives the earlier `(name, status)` form."""
        raise NotImplementedError(f"{self.name} cannot read stages")

    def checks(self, ref: str) -> list[Check]:
        """The checks of a branch, a commit sha or a pull request number, newest state; NotImplementedError when the CI has none."""
        raise NotImplementedError(f"{self.name} cannot read checks")

    def wait(self, ctx: Context, run: RunRef, timeout: int = 1800) -> RunResult:
        """Block until pipeline finishes or timeout."""
        raise NotImplementedError(f"{self.name} cannot wait for runs")

    def logs(self, ctx: Context, run: RunRef) -> Iterator[str]:
        """Stream pipeline logs."""
        raise NotImplementedError(f"{self.name} cannot read logs")

    def log(
        self,
        job: str,
        number: int,
        start: int = 0,
        node: str | None = None,
        limit: int | None = None,
    ) -> LogChunk:
        """At most `limit` bytes (`LOG_WINDOW` when None) of one run's log from offset `start`, ending on a line break where one falls inside — the console, or one stage or step when `node` names it; read again from `next_start` while `more`. A runner never holds more than the window."""
        raise NotImplementedError(f"{self.name} cannot read a log")

    def log_size(self, job: str, number: int, node: str | None = None) -> int:
        """The length in bytes of one run's log as it stands, the console or one stage or step when `node` names it; NotImplementedError when the runner cannot tell."""
        raise NotImplementedError(f"{self.name} cannot tell a log's size")

    def log_tail(
        self,
        job: str,
        number: int,
        node: str | None = None,
        limit: int | None = None,
    ) -> LogChunk:
        """The last window of one run's log, from the first whole line in it, with `start` and `size` set; follow on from `next_start` while `more`. A runner that cannot tell the size answers the first window."""
        try:
            size = self.log_size(job, number, node)
        except NotImplementedError:
            return replace(self.log(job, number, 0, node, limit), start=0)

        return replace(self.log_before(job, number, size, node, limit), size=size)

    def log_before(
        self,
        job: str,
        number: int,
        end: int,
        node: str | None = None,
        limit: int | None = None,
    ) -> LogChunk:
        """At most `limit` bytes (`LOG_WINDOW` when None) of one run's log ending at offset `end`, from the first whole line in them; `start` says where the text begins."""
        end = max(0, int(end))
        start = max(0, end - int(limit or LOG_WINDOW))

        if start == end:
            return LogChunk(text="", next_start=end, start=end)

        chunk = self.log(job, number, start, node, end - start)
        text = chunk.text
        cut = text.find("\n") if start else -1

        if cut != -1 and cut + 1 < len(text):
            text = text[cut + 1 :]
            start = chunk.next_start - len(text.encode("utf-8"))

        return replace(chunk, text=text, start=start)

    def log_stream(
        self,
        job: str,
        number: int,
        start: int = 0,
        node: str | None = None,
        limit: int | None = None,
    ) -> Iterator[LogChunk]:
        """The log as it stands, window by window through `log`, without holding more than one; it ends when the run has nothing more written. NotImplementedError when the runner cannot read a log."""
        while True:
            chunk = self.log(job, number, start, node, limit)

            if chunk.text:
                yield chunk

            if not chunk.text or not chunk.more or chunk.next_start <= start:
                return

            start = chunk.next_start

    def tests(self, job: str, number: int) -> TestReport | None:
        """The test report of one run; None when it published none."""
        raise NotImplementedError(f"{self.name} cannot read test reports")

    def artifacts(self, job: str, number: int) -> list[Artifact]:
        """The files one run archived."""
        raise NotImplementedError(f"{self.name} cannot list artifacts")

    def artifact(self, job: str, number: int, path: str) -> Iterator[bytes]:
        """The content of one archived file, in chunks."""
        raise NotImplementedError(f"{self.name} cannot read artifacts")

    def queue(self) -> list[QueueItem]:
        """The runs waiting to start."""
        raise NotImplementedError(f"{self.name} cannot read its queue")

    def executors(self) -> list[Executor]:
        """The slots runs execute on and what each runs."""
        raise NotImplementedError(f"{self.name} cannot list executors")

    def pending_inputs(self, job: str, number: int) -> list[PendingInput]:
        """The questions one run waits on."""
        raise NotImplementedError(f"{self.name} cannot read pending inputs")


__all__ = [
    "Artifact",
    "CIRunner",
    "Cause",
    "Change",
    "Executor",
    "LOG_WINDOW",
    "LogChunk",
    "PendingInput",
    "QueueItem",
    "Stage",
    "TestFailure",
    "TestReport",
    "stage_tuples",
]
