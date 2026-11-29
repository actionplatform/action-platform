"""action_platform.providers.ci.github_actions — the shape of a workflow run."""

from __future__ import annotations

import unittest
import urllib.error
from unittest import mock

from action_platform.core.exception import ProviderError
from action_platform.providers.ci.factory import build_ci_runner, embedded_ci_kind
from action_platform.providers.ci.github_actions import CIGithubActions

RUN = {
    "id": 9001,
    "name": "CI",
    "status": "completed",
    "conclusion": "failure",
    "event": "push",
    "head_branch": "main",
    "head_sha": "def456",
    "html_url": "https://github.com/acme/x/actions/runs/9001",
    "run_started_at": "2026-09-17T10:00:00Z",
    "updated_at": "2026-09-17T10:02:30Z",
}


class GithubActionsTest(unittest.TestCase):
    def setUp(self):
        self.ci = CIGithubActions(repo="acme/x", token="ghp")

    def test_completed_run(self):
        run = CIGithubActions._run(RUN)

        self.assertEqual(run.number, 9001)
        self.assertEqual(run.status, "failure")
        self.assertEqual(run.branch, "main")
        self.assertEqual(run.trigger, "push")
        self.assertEqual(run.duration_ms, 150_000)

    def test_in_progress_has_no_duration(self):
        run = CIGithubActions._run({**RUN, "status": "in_progress", "conclusion": None})

        self.assertEqual(run.status, "running")
        self.assertIsNone(run.duration_ms)

    def test_every_workflow_or_one_file(self):
        with mock.patch(
            "action_platform.providers.ci.github_actions.rest.call"
        ) as call:
            call.return_value = {"workflow_runs": []}
            self.ci.runs("")
            self.ci.runs("ci.yml", limit=5)

        urls = [c.args[1] for c in call.call_args_list]
        self.assertEqual(
            urls[0], "https://api.github.com/repos/acme/x/actions/runs?per_page=50"
        )
        self.assertEqual(
            urls[1],
            "https://api.github.com/repos/acme/x/actions/workflows/ci.yml/runs?per_page=5",
        )


class FactoryTest(unittest.TestCase):
    def test_embedded_kind_of_a_source_host(self):
        self.assertEqual(embedded_ci_kind("github"), "github_actions")
        self.assertEqual(embedded_ci_kind("generic"), "none")
        self.assertEqual(embedded_ci_kind(None), "none")

    def test_build(self):
        self.assertEqual(
            build_ci_runner("github_actions", repo="a/b").name, "github_actions"
        )
        self.assertEqual(build_ci_runner("none").runs("x"), [])


JOBS = {
    "jobs": [
        {
            "id": 11,
            "name": "lint",
            "status": "completed",
            "conclusion": "success",
            "started_at": "2026-09-17T10:00:00Z",
            "completed_at": "2026-09-17T10:00:30Z",
        },
        {
            "id": 12,
            "name": "test",
            "status": "completed",
            "conclusion": "failure",
            "started_at": "2026-09-17T10:00:00Z",
            "completed_at": "2026-09-17T10:02:00Z",
        },
    ]
}

CHECKS = {
    "check_runs": [
        {
            "name": "test",
            "status": "completed",
            "conclusion": "failure",
            "html_url": "https://github.com/acme/x/runs/12",
            "details_url": "https://github.com/acme/x/actions/runs/9001/job/12",
            "started_at": "2026-09-17T10:00:00Z",
            "completed_at": "2026-09-17T10:02:00Z",
        },
        {"name": "codecov", "status": "in_progress", "conclusion": None},
    ]
}


class Reply:
    def __init__(self, body: bytes):
        self.body = body

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def read(self, size=-1):
        size = len(self.body) if size < 0 else size
        out, self.body = self.body[:size], self.body[size:]

        return out


class GithubActionsReadTest(unittest.TestCase):
    def setUp(self):
        self.ci = CIGithubActions(repo="acme/x", token="ghp")
        self.logs = {11: b"lint ok\n", 12: b"one\ntwo\nboom\n"}

    def patched(self, answers):
        calls = []

        def call(method, url, headers, body=None, ok=(200, 201, 204)):
            calls.append(url)

            return next(v for k, v in answers.items() if k in url)

        return calls, mock.patch(
            "action_platform.providers.ci.github_actions.rest.call", side_effect=call
        )

    def opened(self):
        def urlopen(request, timeout=None):
            job = int(request.full_url.split("/jobs/")[1].split("/")[0])

            return Reply(self.logs[job])

        return mock.patch(
            "action_platform.providers.ci.github_actions.destination.urlopen",
            side_effect=urlopen,
        )

    def test_the_jobs_of_a_run_are_its_stages(self):
        _, patch = self.patched({"/jobs": JOBS})

        with patch:
            stages = self.ci.stages("ci.yml", 9001)

        self.assertEqual(
            [(s.id, s.name, s.status, s.duration_ms) for s in stages],
            [("11", "lint", "success", 30_000), ("12", "test", "failure", 120_000)],
        )

    def test_a_run_log_is_its_failed_jobs(self):
        _, patch = self.patched({"/jobs": JOBS})

        with patch, self.opened():
            chunk = self.ci.log("ci.yml", 9001)

        self.assertEqual(chunk.text, "==> test <==\none\ntwo\nboom\n")
        self.assertFalse(chunk.more)

    def test_a_run_without_a_failure_logs_every_job(self):
        ok = {"jobs": [{**j, "conclusion": "success"} for j in JOBS["jobs"]]}
        _, patch = self.patched({"/jobs": ok})

        with patch, self.opened():
            chunk = self.ci.log("ci.yml", 9001)

        self.assertIn("==> lint <==", chunk.text)
        self.assertIn("==> test <==", chunk.text)

    def test_one_job_log_is_windowed_on_line_ends(self):
        with self.opened():
            first = self.ci.log("ci.yml", 9001, node="12", limit=6)
            rest = self.ci.log("ci.yml", 9001, first.next_start, "12", 100)

        self.assertEqual((first.text, first.more), ("one\n", True))
        self.assertEqual((rest.text, rest.more), ("two\nboom\n", False))

    def test_the_tail_is_the_end_of_the_log_from_a_whole_line(self):
        self.logs[12] = b"".join(b"line %d\n" % n for n in range(1000))

        with self.opened():
            tail = self.ci.log_tail("ci.yml", 9001, node="12", limit=30)

        size = len(self.logs[12])
        self.assertEqual(tail.text, "line 997\nline 998\nline 999\n")
        self.assertEqual((tail.size, tail.next_start, tail.more), (size, size, False))
        self.assertEqual(tail.start, size - len(tail.text))

    def test_the_tail_of_a_run_is_the_end_of_its_failed_jobs(self):
        _, patch = self.patched({"/jobs": JOBS})

        with patch, self.opened():
            tail = self.ci.log_tail("ci.yml", 9001, limit=8)

        self.assertEqual(tail.text, "boom\n")
        self.assertEqual(tail.size, len(b"==> test <==\none\ntwo\nboom\n"))

    def test_the_size_and_the_window_before_an_offset_follow_the_download(self):
        with self.opened():
            size = self.ci.log_size("ci.yml", 9001, node="12")
            before = self.ci.log_before("ci.yml", 9001, size - 5, node="12", limit=6)

        self.assertEqual(size, 13)
        self.assertEqual(before.text, "two\n")

    def test_a_job_log_longer_than_the_cap_keeps_its_end(self):
        from action_platform.providers.ci import github_actions

        self.logs[12] = b"a" * 50 + b"\nend\n"

        with (
            mock.patch.object(github_actions, "MAX_JOB_LOG", 10),
            mock.patch.object(github_actions, "READ_CHUNK", 4),
            self.opened(),
        ):
            chunk = self.ci.log("ci.yml", 9001, node="12")

        self.assertEqual(chunk.text, "aaaaa\nend\n")

    def test_a_log_that_cannot_be_read_says_so(self):
        error = urllib.error.HTTPError("u", 410, "gone", {}, None)

        with (
            mock.patch(
                "action_platform.providers.ci.github_actions.destination.urlopen",
                side_effect=error,
            ),
            self.assertRaises(ProviderError),
        ):
            self.ci.log("ci.yml", 9001, node="12")

    def test_the_checks_of_a_branch_say_where_their_log_is(self):
        calls, patch = self.patched({"/check-runs": CHECKS})

        with patch:
            checks = self.ci.checks("feature/x")

        self.assertTrue(
            calls[0].endswith("/commits/feature%2Fx/check-runs?per_page=100")
        )
        self.assertEqual(
            [(c.name, c.status, c.run, c.job) for c in checks],
            [("test", "failure", 9001, "12"), ("codecov", "running", None, None)],
        )

    def test_a_pull_request_number_is_read_through_its_head(self):
        calls, patch = self.patched(
            {"/pulls/7": {"head": {"sha": "abc"}}, "/check-runs": CHECKS}
        )

        with patch:
            self.ci.checks("7")

        self.assertTrue(calls[1].endswith("/commits/abc/check-runs?per_page=100"))

    def test_checks_need_a_ref(self):
        with self.assertRaises(ProviderError):
            self.ci.checks(" ")
