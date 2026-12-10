"""App › CI › Pipelines: every job of an app read live through the CIRunner contract — runs, stages, logs, tests, artifacts — and the organization's queue and executors."""

from __future__ import annotations

import unittest
from collections.abc import Iterator
from datetime import datetime, timedelta, timezone
from unittest import mock

from action_platform.abc.ci_runner import (
    LOG_WINDOW,
    Artifact,
    Check,
    CIRunner,
    Executor,
    LogChunk,
    PendingInput,
    QueueItem,
    Stage,
    TestFailure,
    TestReport,
)
from action_platform.core.context import Cause, Change, Run
from action_platform.core.exception import ProviderError
from action_platform.core.security.redact import redact
from app.services.ci.pipelines import DEFAULT_LOG_BYTES, MAX_LOG_BYTES, capped
from tests.support import seat_everywhere
from tests.test_access import GateCase

try:
    from fastapi.testclient import TestClient
except ImportError:
    TestClient = None

CI_JOB = "team/demo/main"
CD_JOB = "team/demo-deploy"
LOG = "Started by user ana\n\x1b[32mok\x1b[0m\ntoken ghp_abcdefghijklmnopqrstuvwxyz0123456789\n"


class FakeRunner(CIRunner):
    name = "jenkins"

    def __init__(self) -> None:
        self.calls: list[tuple] = []
        self.console_size = len(LOG.encode())

    def runs(self, job: str, limit: int = 50) -> list[Run]:
        self.calls.append(("runs", job))

        if job == CI_JOB:
            return [
                Run(
                    number=8,
                    status="running",
                    branch="main",
                    started_at=datetime(2026, 11, 26, 10, tzinfo=timezone.utc),
                ),
                Run(
                    number=7,
                    status="failure",
                    branch="main",
                    started_at=datetime(2026, 11, 25, 10, tzinfo=timezone.utc),
                ),
            ]

        return [
            Run(
                number=3,
                status="success",
                trigger="platform deploy",
                url="https://ci.acme.io/job/demo-deploy/3/",
                params={"VERSION": "v1.2.0"},
                started_at=datetime(2026, 11, 25, 12, tzinfo=timezone.utc),
            )
        ]

    def run(self, job: str, number: int) -> Run:
        return Run(
            number=number,
            status="running" if number == 8 else "failure",
            branch="main",
            sha="abc1234",
            params={"STAGE": "dev", "TOKEN": "glpat-abcdefghijklmnopqrstu"},
            causes=[Cause("Started by GitHub push", "ana")],
            changes=[Change("abc1234", "ana", "feat: x")],
        )

    def stages(self, job: str, number: int) -> list[Stage]:
        return [
            Stage(id="1", name="Build", status="success", duration_ms=1000),
            Stage(id="2", name="Test", status="running"),
            Stage(id="3", name="unit", status="success", parent_id="2"),
            Stage(id="4", name="e2e", status="running", parent_id="2"),
        ]

    def pending_inputs(self, job: str, number: int) -> list[PendingInput]:
        return [PendingInput(id="Approve", message="Ship to prod?")]

    def log(
        self,
        job: str,
        number: int,
        start: int = 0,
        node: str | None = None,
        limit: int | None = None,
    ) -> LogChunk:
        self.calls.append(("log", job, number, start, node))

        if node:
            return LogChunk(text=f"stage {node}\n", next_start=10, more=False)

        if start >= self.console_size:
            return LogChunk(text="", next_start=start, more=number == 8)

        return LogChunk(
            text=LOG.encode()[start:].decode(),
            next_start=self.console_size,
            more=number == 8,
        )

    def tests(self, job: str, number: int) -> TestReport | None:
        if number == 8:
            return None

        return TestReport(
            total=10,
            failed=1,
            skipped=2,
            failures=[TestFailure("test_x", "Suite", "boom", "trace")],
        )

    def artifacts(self, job: str, number: int) -> list[Artifact]:
        return [Artifact("dist/app.tar.gz", 4)]

    def artifact(self, job: str, number: int, path: str) -> Iterator[bytes]:
        self.calls.append(("artifact", path))
        yield b"ab"
        yield b"cd"

    def queue(self) -> list[QueueItem]:
        return [
            QueueItem(job=f"{CI_JOB}", why="Waiting for next available executor"),
            QueueItem(job="other-team/secret", why="Waiting on other-team/secret #2"),
        ]

    def executors(self) -> list[Executor]:
        return [
            Executor(node="built-in", busy=True, job=CD_JOB, number=3),
            Executor(node="agent-1", busy=True, job="other-team/secret", number=9),
            Executor(node="agent-2", busy=False),
        ]


class Silent(CIRunner):
    name = "jenkins"

    def runs(self, job: str, limit: int = 50) -> list[Run]:
        return [Run(number=1, status="success")]

    def run(self, job: str, number: int) -> Run:
        return Run(number=number, status="success")


class HelpersTest(unittest.TestCase):
    def test_capped_keeps_the_end(self):
        text = "".join(f"line {i}\n" for i in range(100_000))
        out, truncated = capped(text)

        self.assertTrue(truncated)
        self.assertLessEqual(len(out.encode()), MAX_LOG_BYTES + 100)
        self.assertTrue(out.endswith("line 99999\n"))
        self.assertTrue(out.startswith("["))
        self.assertEqual(capped("short\n"), ("short\n", False))

    def test_redact_masks_known_secret_shapes(self):
        text = redact(
            "a ghp_abcdefghijklmnopqrstuvwxyz0123456789 b AKIAABCDEFGHIJKLMNOP "
            "Authorization: Bearer abcdefghijkl c"
        )

        self.assertNotIn("ghp_", text)
        self.assertNotIn("AKIA", text)
        self.assertNotIn("abcdefghijkl c", text)
        self.assertIn("Authorization: Bearer ****", text)


@unittest.skipUnless(TestClient, "fastapi is not installed")
class PipelinesCase(GateCase):
    def setUp(self):
        super().setUp()
        from app.core.db.models import App, CiHost
        from app.repositories.configuration.config_store import ConfigStore

        registry_id = self.register()
        with self.app.state.db.session() as s:
            s.add(
                CiHost(
                    id="ci1",
                    organization_id=self.org["id"],
                    kind="jenkins",
                    name="Jenkins",
                    base_url="https://ci.acme.io",
                    token_encrypted=self.app.state.sealer.seal("tok"),
                )
            )
            s.flush()
            app = s.get(App, "a1")
            app.ci_host_id = "ci1"
            app.ci_job = CI_JOB
        store = ConfigStore(self.app.state.db)
        data = store.get(registry_id) or {}
        data["deploy"] = {
            "targets": [
                {
                    "name": "dev",
                    "kind": "aws-lambda",
                    "run_by": "jenkins",
                    "job": CD_JOB,
                    "version_parameter": "VERSION",
                    "stages": ["dev"],
                },
                {
                    "name": "gha",
                    "kind": "x",
                    "run_by": "github_actions",
                    "workflow": "d.yml",
                },
            ]
        }
        store.set(registry_id, data)
        self.runner = FakeRunner()
        self.patches = [
            mock.patch(
                "app.services.ci.service.CiService.runner_for",
                return_value=self.runner,
            ),
            mock.patch(
                "app.services.ci.service.CiService.host_runner",
                return_value=self.runner,
            ),
        ]
        for p in self.patches:
            p.start()
            self.addCleanup(p.stop)
        self.base = "/api/v1/projects/p1/apps/a1/ci/runs"

    def as_viewer(self) -> None:
        with self.app.state.db.session() as s:
            seat_everywhere(s, "viewer")


@unittest.skipUnless(TestClient, "fastapi is not installed")
class PipelinesTest(PipelinesCase):
    def test_runs_list_every_job_newest_first(self):
        self.as_viewer()
        res = self.client.get(self.base, headers=self.h())

        self.assertEqual(res.status_code, 200, res.text)
        body = res.json()
        self.assertEqual(body["kind"], "jenkins")
        self.assertEqual(
            [(j["name"], j["kind"]) for j in body["jobs"]],
            [(CI_JOB, "ci"), (CD_JOB, "cd")],
        )
        self.assertEqual(body["jobs"][1]["label"], "dev · dev")
        self.assertEqual(
            [(r["job"], r["number"]) for r in body["runs"]],
            [(CI_JOB, 8), (CD_JOB, 3), (CI_JOB, 7)],
        )

        failed = self.client.get(
            self.base, params={"job": CI_JOB, "status": "failure"}, headers=self.h()
        ).json()
        self.assertEqual([r["number"] for r in failed["runs"]], [7])

    def test_runs_come_one_page_at_a_time_with_the_total(self):
        self.as_viewer()
        second = self.client.get(
            self.base, params={"page": 2, "per": 2}, headers=self.h()
        ).json()

        self.assertEqual(
            [(r["job"], r["number"]) for r in second["runs"]], [(CI_JOB, 7)]
        )
        self.assertEqual((second["total"], second["page"], second["per"]), (3, 2, 2))

    def test_a_running_build_shows_the_tag_its_version_parameter_names(self):
        self.as_viewer()
        running = Run(
            number=9,
            status="running",
            branch="main",
            params={"VERSION": "v0.21.1"},
        )
        finished = Run(
            number=8,
            status="success",
            branch="tags/v0.21.0",
            params={"VERSION": "v0.21.0"},
        )
        plain = Run(number=7, status="success", branch="main")

        with (
            mock.patch.object(self.runner, "runs", return_value=[running, finished]),
            mock.patch.object(self.runner, "run", return_value=running),
        ):
            listed = self.client.get(
                self.base, params={"job": CD_JOB}, headers=self.h()
            ).json()
            detail = self.client.get(
                f"{self.base}/9", params={"job": CD_JOB}, headers=self.h()
            ).json()

        self.assertEqual(
            [(r["number"], r["branch"]) for r in listed["runs"]],
            [(9, "tags/v0.21.1"), (8, "tags/v0.21.0")],
        )
        self.assertEqual(detail["run"]["branch"], "tags/v0.21.1")

        with mock.patch.object(self.runner, "runs", return_value=[plain]):
            kept = self.client.get(
                self.base, params={"job": CD_JOB}, headers=self.h()
            ).json()

        self.assertEqual(kept["runs"][0]["branch"], "main")

    def test_a_job_the_app_does_not_name_is_refused(self):
        for path in ("", "/7", "/7/log", "/7/tests", "/7/artifacts"):
            res = self.client.get(
                f"{self.base}{path}",
                params={"job": "other-team/secret"},
                headers=self.h(),
            )
            self.assertEqual(res.status_code, 404, (path, res.text))

        self.assertNotIn(("runs", "other-team/secret"), self.runner.calls)

    def test_run_detail_has_stages_inputs_causes_and_masks_parameters(self):
        self.as_viewer()
        res = self.client.get(
            f"{self.base}/8", params={"job": CI_JOB}, headers=self.h()
        )

        self.assertEqual(res.status_code, 200, res.text)
        body = res.json()
        self.assertEqual(body["run"]["status"], "running")
        self.assertEqual(body["causes"], ["Started by GitHub push (ana)"])
        self.assertEqual(body["parameters"]["STAGE"], "dev")
        self.assertNotIn("glpat", body["parameters"]["TOKEN"])
        self.assertEqual(body["changes"][0]["sha"], "abc1234")
        self.assertEqual(
            [(s["name"], s["parent_id"]) for s in body["stages"]],
            [("Build", None), ("Test", None), ("unit", "2"), ("e2e", "2")],
        )
        self.assertEqual(
            body["pending_inputs"], [{"id": "Approve", "message": "Ship to prod?"}]
        )
        self.assertEqual(
            body["supports"], {"log": True, "tests": True, "artifacts": True}
        )

    def test_a_runner_without_the_reads_hides_them(self):
        silent = Silent()
        with (
            mock.patch(
                "app.services.ci.service.CiService.runner_for", return_value=silent
            ),
        ):
            body = self.client.get(
                f"{self.base}/1", params={"job": CI_JOB}, headers=self.h()
            ).json()
            log = self.client.get(
                f"{self.base}/1/log", params={"job": CI_JOB}, headers=self.h()
            )

        self.assertIsNone(body["stages"])
        self.assertEqual(
            body["supports"], {"log": False, "tests": False, "artifacts": False}
        )
        self.assertEqual(log.status_code, 404)

    def test_log_follows_by_offset_and_masks_secrets(self):
        self.as_viewer()
        first = self.client.get(
            f"{self.base}/8/log", params={"job": CI_JOB}, headers=self.h()
        ).json()

        self.assertTrue(first["more"])
        self.assertIn("\x1b[32mok", first["text"])
        self.assertNotIn("ghp_", first["text"])
        nxt = self.client.get(
            f"{self.base}/8/log",
            params={"job": CI_JOB, "start": first["next_start"]},
            headers=self.h(),
        ).json()
        self.assertEqual(nxt["text"], "")
        self.assertEqual(nxt["next_start"], first["next_start"])

        stage = self.client.get(
            f"{self.base}/8/log", params={"job": CI_JOB, "node": "3"}, headers=self.h()
        ).json()
        self.assertEqual(stage["text"], "stage 3\n")
        self.assertIn(("log", CI_JOB, 8, 0, "3"), self.runner.calls)

        bad = self.client.get(
            f"{self.base}/8/log", params={"job": CI_JOB, "start": -1}, headers=self.h()
        )
        self.assertEqual(bad.status_code, 400)

    def test_log_download_streams_the_whole_console(self):
        res = self.client.get(
            f"{self.base}/7/log/download", params={"job": CI_JOB}, headers=self.h()
        )

        self.assertEqual(res.status_code, 200)
        self.assertIn("attachment", res.headers["content-disposition"])
        self.assertIn("ok", res.text)
        self.assertNotIn("ghp_", res.text)

    def test_tests_and_artifacts(self):
        self.as_viewer()
        report = self.client.get(
            f"{self.base}/7/tests", params={"job": CI_JOB}, headers=self.h()
        ).json()["report"]

        self.assertEqual(
            (report["total"], report["passed"], report["failed"]), (10, 7, 1)
        )
        self.assertEqual(report["failures"][0]["name"], "test_x")
        self.assertIsNone(
            self.client.get(
                f"{self.base}/8/tests", params={"job": CI_JOB}, headers=self.h()
            ).json()["report"]
        )

        listed = self.client.get(
            f"{self.base}/7/artifacts", params={"job": CI_JOB}, headers=self.h()
        ).json()
        self.assertEqual(listed["artifacts"], [{"path": "dist/app.tar.gz", "size": 4}])

        res = self.client.get(
            f"{self.base}/7/artifacts/download",
            params={"job": CI_JOB, "path": "dist/app.tar.gz"},
            headers=self.h(),
        )
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.content, b"abcd")
        self.assertEqual(res.headers["content-type"], "application/octet-stream")
        self.assertIn('filename="app.tar.gz"', res.headers["content-disposition"])

        unlisted = self.client.get(
            f"{self.base}/7/artifacts/download",
            params={"job": CI_JOB, "path": "../../credentials.xml"},
            headers=self.h(),
        )
        self.assertEqual(unlisted.status_code, 404)
        self.assertNotIn(("artifact", "../../credentials.xml"), self.runner.calls)

    def test_upstream_failure_is_a_502(self):
        with mock.patch.object(FakeRunner, "run", side_effect=ProviderError("refused")):
            res = self.client.get(
                f"{self.base}/7", params={"job": CI_JOB}, headers=self.h()
            )

        self.assertEqual(res.status_code, 502)

    def test_a_token_limited_to_another_app_cannot_read(self):
        from app.core.db.models import App

        with self.app.state.db.session() as s:
            s.add(App(id="a2", project_id="p1", registry_id="r2", name="other"))
        token = self.token(f"read org:{self.org['id']} project:p1 app:a2")
        mine = self.token(f"read org:{self.org['id']} project:p1 app:a1")

        self.assertEqual(
            self.client.get(self.base, headers=self.h(mine)).status_code, 200
        )
        self.assertEqual(
            self.client.get(self.base, headers=self.h(token)).status_code, 404
        )
        self.assertEqual(
            self.client.get(
                f"{self.base}/7/log", params={"job": CI_JOB}, headers=self.h(token)
            ).status_code,
            404,
        )

    def test_outsiders_cannot_read(self):
        self.assertEqual(self.client.get(self.base).status_code, 401)

    def test_activity_names_only_the_callers_jobs(self):
        self.as_viewer()
        res = self.client.get("/api/v1/ci-hosts/activity", headers=self.h())

        self.assertEqual(res.status_code, 200, res.text)
        host = res.json()["hosts"][0]
        self.assertEqual(host["name"], "Jenkins")
        self.assertEqual(host["queue"][0]["app"]["app_id"], "a1")
        self.assertEqual(host["queue"][0]["why"], "Waiting for next available executor")
        self.assertEqual(host["queue"][1], {"since": None, "why": None, "app": None})
        self.assertEqual(
            [
                (e["node"], e["busy"], e["number"], (e["app"] or {}).get("job"))
                for e in host["executors"]
            ],
            [
                ("built-in", True, 3, CD_JOB),
                ("agent-1", True, None, None),
                ("agent-2", False, None, None),
            ],
        )
        self.assertNotIn("other-team", res.text)

    def test_app_queue_reads_the_apps_ci_server_with_other_jobs_anonymous(self):
        self.as_viewer()
        res = self.client.get("/api/v1/projects/p1/apps/a1/ci/queue", headers=self.h())

        self.assertEqual(res.status_code, 200, res.text)
        body = res.json()
        self.assertEqual((body["id"], body["kind"]), ("ci1", "jenkins"))
        self.assertEqual(body["queue"][0]["app"]["job"], CI_JOB)
        self.assertEqual(body["queue"][1], {"since": None, "why": None, "app": None})
        self.assertEqual(
            [(e["node"], e["number"]) for e in body["executors"]],
            [("built-in", 3), ("agent-1", None), ("agent-2", None)],
        )
        self.assertNotIn("other-team", res.text)
        self.assertNotIn("tok", res.text)
        self.assertNotIn("ci.acme.io", res.text)

    def test_app_queue_without_a_ci_server_says_so(self):
        from app.core.db.models import App

        with self.app.state.db.session() as s:
            s.get(App, "a1").ci_host_id = None

        res = self.client.get("/api/v1/projects/p1/apps/a1/ci/queue", headers=self.h())

        self.assertEqual(res.status_code, 400, res.text)
        self.assertIn("link it to a CI server", res.text)

    def test_app_queue_is_refused_to_a_token_of_another_app_and_outsiders(self):
        from app.core.db.models import App

        with self.app.state.db.session() as s:
            s.add(App(id="a2", project_id="p1", registry_id="r2", name="other"))
        token = self.token(f"read org:{self.org['id']} project:p1 app:a2")
        url = "/api/v1/projects/p1/apps/a1/ci/queue"

        self.assertEqual(self.client.get(url, headers=self.h(token)).status_code, 404)
        self.assertEqual(self.client.get(url).status_code, 401)

    def test_a_deploy_finds_the_run_it_dispatched(self):
        self.as_viewer()
        url = "/api/v1/projects/p1/apps/a1/ci/deploy-runs"
        found = self.client.get(
            url,
            params={
                "stage": "dev",
                "version": "1.2.0",
                "since": "2026-11-25T11:59:00Z",
            },
            headers=self.h(),
        ).json()["runs"]

        self.assertEqual(
            [(r["target"], r["run"]["job"], r["run"]["number"]) for r in found],
            [("dev", CD_JOB, 3)],
        )

        for params in (
            {"stage": "dev", "version": "9.9.9"},
            {"stage": "dev", "version": "1.2.0", "since": "2026-11-26T00:00:00Z"},
            {"stage": "prod", "version": "1.2.0"},
        ):
            res = self.client.get(url, params=params, headers=self.h())
            self.assertEqual(res.json()["runs"], [], params)

        by_link = self.client.get(
            url,
            params={
                "stage": "dev",
                "version": "0.0.1",
                "url": "https://ci.acme.io/job/demo-deploy/3/",
            },
            headers=self.h(),
        ).json()["runs"]
        self.assertEqual([r["run"]["number"] for r in by_link], [3])


SECRET = "ghp_abcdefghijklmnopqrstuvwxyz0123456789"
BIG = "".join(f"line {i:07d} {'x' * 40}\n" for i in range(60_000)) + f"token {SECRET}\n"


class Windowed(FakeRunner):
    def __init__(self) -> None:
        super().__init__()
        self.data = BIG.encode()
        self.reads: list[tuple[int, int]] = []

    def log(
        self,
        job: str,
        number: int,
        start: int = 0,
        node: str | None = None,
        limit: int | None = None,
    ) -> LogChunk:
        piece = self.data[start : start + (limit or LOG_WINDOW)]
        self.reads.append((start, len(piece)))

        return LogChunk(
            text=piece.decode(),
            next_start=start + len(piece),
            more=start + len(piece) < len(self.data),
        )


class Sized(Windowed):
    def log_size(self, job: str, number: int, node: str | None = None) -> int:
        return len(self.data)


class Streamed(FakeRunner):
    def __init__(self) -> None:
        super().__init__()
        self.pieces = 0

    def log_stream(
        self,
        job: str,
        number: int,
        start: int = 0,
        node: str | None = None,
        limit: int | None = None,
    ) -> Iterator[LogChunk]:
        data = BIG.encode()

        for at in range(start, len(data), 100_000):
            self.pieces += 1
            yield LogChunk(
                text=data[at : at + 100_000].decode(),
                next_start=at + 100_000,
                more=at + 100_000 < len(data),
            )


@unittest.skipUnless(TestClient, "fastapi is not installed")
class LargeLogTest(PipelinesCase):
    def test_download_reads_window_by_window(self):
        windowed = Windowed()
        with mock.patch(
            "app.services.ci.service.CiService.runner_for", return_value=windowed
        ):
            res = self.client.get(
                f"{self.base}/7/log/download", params={"job": CI_JOB}, headers=self.h()
            )

        self.assertEqual(res.status_code, 200)
        self.assertGreater(len(windowed.reads), 2)
        self.assertLessEqual(max(n for _, n in windowed.reads), 1024 * 1024)
        self.assertEqual(
            [s for s, _ in windowed.reads][1:],
            [s + n for s, n in windowed.reads][:-1],
        )
        self.assertEqual(res.text.replace("****", SECRET), BIG)
        self.assertNotIn(SECRET, res.text)

    def test_the_json_log_asks_the_runner_for_at_most_the_cap(self):
        windowed = Windowed()
        with mock.patch(
            "app.services.ci.service.CiService.runner_for", return_value=windowed
        ):
            body = self.client.get(
                f"{self.base}/7/log", params={"job": CI_JOB}, headers=self.h()
            ).json()

        self.assertEqual(windowed.reads, [(0, DEFAULT_LOG_BYTES)])
        self.assertEqual(body["next_start"], DEFAULT_LOG_BYTES)
        self.assertTrue(body["more"])
        self.assertFalse(body["truncated"])

    def test_download_uses_the_runners_stream(self):
        streamed = Streamed()
        with mock.patch(
            "app.services.ci.service.CiService.runner_for", return_value=streamed
        ):
            res = self.client.get(
                f"{self.base}/7/log/download", params={"job": CI_JOB}, headers=self.h()
            )

        self.assertGreater(streamed.pieces, 10)
        self.assertEqual(res.text.replace("****", SECRET), BIG)
        self.assertNotIn(("log", CI_JOB, 7, 0, None), streamed.calls)


@unittest.skipUnless(TestClient, "fastapi is not installed")
class LogTailTest(PipelinesCase):
    def read(self, runner: CIRunner, **params):
        with mock.patch(
            "app.services.ci.service.CiService.runner_for", return_value=runner
        ):
            return self.client.get(
                f"{self.base}/7/log",
                params={"job": CI_JOB, **params},
                headers=self.h(),
            )

    def test_the_tail_reads_only_the_end_of_the_console(self):
        sized = Sized()
        body = self.read(sized, tail=True).json()
        size = len(BIG.encode())

        self.assertEqual(sized.reads, [(size - DEFAULT_LOG_BYTES, DEFAULT_LOG_BYTES)])
        self.assertEqual(body["size"], size)
        self.assertEqual(body["next_start"], size)
        self.assertFalse(body["more"])
        self.assertGreater(body["start"], size - DEFAULT_LOG_BYTES)
        self.assertTrue(body["text"].startswith("line "))
        self.assertTrue(body["text"].endswith("token ****\n"))
        self.assertEqual(
            len(body["text"].replace("****", SECRET).encode()), size - body["start"]
        )

    def test_without_a_size_the_tail_is_the_first_window(self):
        windowed = Windowed()
        body = self.read(windowed, tail=True).json()

        self.assertEqual(windowed.reads, [(0, DEFAULT_LOG_BYTES)])
        self.assertEqual((body["start"], body["size"]), (0, None))
        self.assertTrue(body["more"])

    def test_the_window_before_an_offset_ends_there(self):
        sized = Sized()
        body = self.read(sized, before=1_000_000).json()

        self.assertEqual(
            sized.reads, [(1_000_000 - DEFAULT_LOG_BYTES, DEFAULT_LOG_BYTES)]
        )
        self.assertEqual(body["next_start"], 1_000_000)
        self.assertTrue(body["text"].startswith("line "))
        self.assertEqual(BIG.encode()[body["start"] : 1_000_000], body["text"].encode())

    def test_a_limit_narrows_the_window_and_the_ceiling_holds(self):
        windowed = Windowed()
        body = self.read(windowed, limit=1000).json()

        self.assertEqual(windowed.reads, [(0, 1000)])
        self.assertEqual(body["next_start"], 1000)
        self.assertEqual(self.read(Windowed(), limit=0).status_code, 400)
        self.assertEqual(
            self.read(Windowed(), limit=MAX_LOG_BYTES + 1).status_code, 400
        )

    def test_a_limit_narrows_the_tail_too(self):
        sized = Sized()
        self.read(sized, tail=True, limit=2000)

        self.assertEqual(sized.reads, [(len(BIG.encode()) - 2000, 2000)])

    def test_console_annotations_are_stripped(self):
        noted = Windowed()
        noted.data = (
            "\x1b[8mha:////4ABCdef0123456789+/=\x1b[0mhello\nha:////4ZZZ999aaa== world\n"
        ).encode()
        body = self.read(noted).json()

        self.assertEqual(body["text"], "hello\n world\n")

    def test_a_read_from_an_offset_says_where_it_starts(self):
        body = self.read(Windowed(), start=1000).json()

        self.assertEqual(body["start"], 1000)

    def test_tail_and_before_are_one_or_the_other(self):
        self.assertEqual(self.read(Sized(), tail=True, before=10).status_code, 400)
        self.assertEqual(self.read(Sized(), before=-1).status_code, 400)


class Waiting(FakeRunner):
    def checks(self, ref: str) -> list[Check]:
        started = datetime.now(timezone.utc) - timedelta(minutes=10)

        return [
            Check(name="build", status="queued", started_at=started),
            Check(name="test", status="failure"),
            Check(name="lint", status="success", started_at=started, duration_ms=5),
        ]


class Checking(FakeRunner):
    def checks(self, ref: str) -> list[Check]:
        self.calls.append(("checks", ref))

        return [
            Check(name="test", status="failure", run=9001, job="12"),
            Check(name="lint", status="success"),
        ]


@unittest.skipUnless(TestClient, "fastapi is not installed")
class ChecksTest(PipelinesCase):
    def read(self, runner: CIRunner, **params):
        with mock.patch(
            "app.services.ci.service.CiService.runner_for", return_value=runner
        ):
            return self.client.get(
                "/api/v1/projects/p1/apps/a1/ci/checks",
                params=params,
                headers=self.h(),
            )

    def test_the_checks_of_a_ref_are_read_through_the_runner(self):
        runner = Checking()
        self.as_viewer()
        res = self.read(runner, ref="feature/x")

        self.assertEqual(res.status_code, 200, res.text)
        body = res.json()
        self.assertEqual((body["kind"], body["ref"]), ("jenkins", "feature/x"))
        self.assertEqual(
            [(c["name"], c["status"], c["run"], c["job"]) for c in body["checks"]],
            [("test", "failure", 9001, "12"), ("lint", "success", None, None)],
        )
        self.assertIn(("checks", "feature/x"), runner.calls)

    def test_a_waiting_check_has_its_wait_and_the_problems_list_names_it(self):
        self.as_viewer()
        body = self.read(Waiting(), ref="feature/x").json()
        waits = {c["name"]: c["elapsed_ms"] for c in body["checks"]}

        self.assertGreaterEqual(waits["build"], 600_000)
        self.assertIsNone(waits["test"])
        self.assertIsNone(waits["lint"])
        self.assertEqual(body["problems"], ["build queued for 10 min", "test failed"])

    def test_without_a_ref_it_is_the_default_branch(self):
        from app.core.db.models import App, RegistryEntry

        with self.app.state.db.session() as s:
            entry = s.get(RegistryEntry, s.get(App, "a1").registry_id)
            entry.default_branch = "main"

        self.assertEqual(self.read(Checking()).json()["ref"], "main")

    def test_a_ci_without_checks_answers_not_found(self):
        res = self.read(FakeRunner(), ref="main")

        self.assertEqual(res.status_code, 404, res.text)
