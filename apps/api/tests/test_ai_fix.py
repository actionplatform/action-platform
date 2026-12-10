"""Fix with AI: the start gate (permission, AI on, budget), one live run per app and kind, and the job on scripted sessions — tests green opens the pull request through the platform's push, tests red or budget spent opens none, a cancelled run stops, the transcript is kept with secrets masked."""

from __future__ import annotations

import json
import subprocess
from collections.abc import Sequence
from pathlib import Path
from unittest import mock

from action_platform.abc.ai import AIProviderError
from action_platform.abc.sandbox import CommandResult, Sandbox
from action_platform.core.ai.agent import Budget
from action_platform.core.context import PRRef
from action_platform.providers.ai import FakeProvider
from action_platform.testing.fixtures import git
from tests.test_security_fix import FixCase

BASE = "/api/v1/projects/p1/apps/a1/ai-fix"
TOKEN = "ghp_" + "b" * 36


class Box(Sandbox):
    """Commands answered by the test: `ap-build test` passes unless told otherwise; git runs for real."""

    isolation = "test"

    def __init__(self, root: Path, tests_pass: bool = True) -> None:
        self.root = root
        self.tests_pass = tests_pass
        self.calls: list[tuple[str, ...]] = []
        self.closed = False

    def run(
        self,
        argv: Sequence[str],
        network: bool = False,
        timeout: float | None = None,
        cwd: str = "",
    ) -> CommandResult:
        self.calls.append(tuple(argv))

        if argv[0] == "git":
            done = subprocess.run(
                list(argv), cwd=self.root, capture_output=True, text=True, check=False
            )

            return CommandResult(tuple(argv), done.returncode, done.stdout, done.stderr)

        if list(argv) == ["ap-build", "test"] and not self.tests_pass:
            return CommandResult(tuple(argv), 1, "FAILED tests/test_x.py::test_add")

        return CommandResult(tuple(argv), 0, "1 passed")

    def close(self) -> None:
        self.closed = True


class AiFixCase(FixCase):
    def setUp(self):
        super().setUp()
        (self.repo / "platform.toml").write_text(
            '[project]\nname = "demo"\nlanguage = "node"\n', encoding="utf-8"
        )
        (self.repo / "src.js").write_text(
            "module.exports = (a, b) => a - b\n", encoding="utf-8"
        )
        git(self.repo, "add", "platform.toml", "src.js")
        git(self.repo, "commit", "-q", "-m", "chore: app")
        self.boxes: list[Box] = []
        self.mode = "sandbox"
        self.tests_pass = True
        self.opened: list[tuple] = []
        refs = mock.patch(
            "app.services.ai_fix.service.host_refs",
            side_effect=lambda url, creds: mock.Mock(
                default_branch="main", branches=self.branches
            ),
        )
        refs.start()
        self.addCleanup(refs.stop)

        def open_pr(
            host, ctx=None, base=None, head=None, title=None, body=None, draft=False
        ):
            self.opened.append((base, head, title, body))

            return PRRef(number=90, url="https://github.com/acme/demo/pull/90")

        host = mock.patch.multiple(
            "action_platform.providers.source.github.SourceGithub",
            open_pr=open_pr,
            open_pull_request_for=lambda self, repo, head, base: None,
            merged_pull_request_for=lambda self, repo, head, base, sha: None,
        )
        host.start()
        self.addCleanup(host.stop)

    def sandbox_ready(self, ready: bool = True) -> None:
        from app.services.jobs.workers import Workers

        report = (
            {"status": "ready", "reason": "", "isolation": "test"}
            if ready
            else {
                "status": "unavailable",
                "reason": "the Docker daemon at tcp://sandbox:2375 does not answer",
                "isolation": "container",
            }
        )
        Workers(self.app.state.db).beat(
            "w1", ["ai_fix"], "host", sandbox=json.dumps(report)
        )

    def enable_ai(self, limit: int = 0) -> None:
        from app.repositories.ai import AiStore

        with self.app.state.db.session() as s:
            AiStore(s, self.app.state.sealer).save(
                self.org["id"],
                "t",
                True,
                "xai",
                "",
                limit,
                key="xai-test-key",
                mode=self.mode,
            )
            s.commit()

        self.sandbox_ready()

    def open(self, root, folder, config) -> Box:
        box = Box(root, self.tests_pass)
        self.boxes.append(box)

        return box

    def start(self, body: dict | None = None):
        return self.client.post(
            BASE, json=body or {"kind": "security_fix_ai"}, headers=self.h()
        )

    def fix(self, fake: FakeProvider, budget: Budget | None = None) -> dict:
        from app.core.db.models import Job
        from app.repositories.workspace.source import get_registry
        from app.services.ai_fix import AiFix

        self.enable_ai()
        job_id = self.start().json()["job_id"]

        with self.app.state.db.session() as s:
            payload = json.loads(s.get(Job, job_id).payload)

        self.job_id = job_id

        return AiFix(
            self.app.state.db,
            self.app.state.sealer,
            get_registry(),
            open=self.open,
            provider=fake,
            budget=budget,
            public_url="https://ap.example",
        ).run(job_id, {**payload, "job_id": job_id})

    def run_view(self) -> dict:
        return self.client.get(f"{BASE}/{self.job_id}", headers=self.h()).json()

    @staticmethod
    def fixing() -> FakeProvider:
        fake = FakeProvider()
        fake.steps = [
            fake.call("read_file", path="src.js"),
            fake.call("patch_file", path="src.js", old="a - b", new="a + b"),
            fake.call("run_command", verb="test"),
            fake.call("finish", summary=f"add() subtracted. Token seen: {TOKEN}"),
        ]

        return fake


class StartTest(AiFixCase):
    def test_refused_while_the_organization_has_not_enabled_ai(self):
        res = self.start()

        self.assertEqual(res.status_code, 409, res.text)
        self.assertIn("has not enabled AI", res.text)

    def test_refused_once_the_monthly_token_limit_is_spent(self):
        from app.repositories.ai import AiStore

        self.enable_ai()

        with self.app.state.db.session() as s:
            store = AiStore(s, self.app.state.sealer)
            store.save(self.org["id"], "t", True, "xai", "", 100)
            store.add_usage(self.org["id"], 80, 40)
            s.commit()

        self.assertEqual(self.start().status_code, 403)

    def test_refused_with_the_reason_while_no_sandbox_is_ready(self):
        self.enable_ai()
        self.sandbox_ready(False)

        res = self.start()

        self.assertEqual(res.status_code, 409, res.text)
        self.assertIn("tcp://sandbox:2375 does not answer", res.text)

    def test_viewers_may_not_start(self):
        self.enable_ai()
        self.role("viewer")

        self.assertEqual(self.start().status_code, 403)

    def test_one_live_job_per_app_and_kind_with_the_brief(self):
        from app.core.db.models import Job

        self.enable_ai()
        first = self.start().json()["job_id"]
        again = self.start().json()["job_id"]

        self.assertEqual(first, again)

        with self.app.state.db.session() as s:
            job = s.get(Job, first)
            payload = json.loads(job.payload)

        self.assertEqual((job.kind, job.app_id), ("ai_fix", "a1"))
        self.assertEqual(payload["kind"], "security_fix_ai")
        self.assertIn("Fix the security vulnerabilities", payload["brief"])
        self.assertEqual(
            self.client.get(f"{BASE}/{first}", headers=self.h()).json()["status"],
            "queued",
        )

    def test_a_ci_fix_names_its_run(self):
        self.enable_ai()

        self.assertEqual(self.start({"kind": "ci_fix_ai"}).status_code, 422)

    def test_runs_as_its_own_job_kind(self):
        from app.services.jobs import handlers  # noqa: F401
        from app.services.jobs.registry import kinds

        self.assertIn("ai_fix", kinds())


class JobTest(AiFixCase):
    def test_tests_green_opens_the_pull_request_through_the_platform_push(self):
        result = self.fix(self.fixing())
        head = result["branch"]

        self.assertEqual(result["status"], "pr_opened", result)
        self.assertRegex(head, r"^bugfix/\d{8}-ai-security$")
        self.assertEqual(result["pull_request"]["number"], 90)
        self.assertEqual(result["files"], ["src.js"])
        self.assertIn("a + b", git(self.repo, "show", f"{head}:src.js"))
        self.assertEqual(
            git(self.repo, "log", "-1", "--format=%s", head),
            "fix(security): fix the vulnerabilities of demo the dependency bump leaves",
        )
        base, opened_head, title, body = self.opened[0]
        self.assertEqual((base, opened_head), ("main", head))
        self.assertIn("## Summary", body)
        self.assertIn("src.js", body)
        self.assertIn("1 passed", body)
        self.assertIn(
            f"https://ap.example/projects/p1/apps/a1/ai-fix/{self.job_id}", body
        )
        self.assertNotIn(TOKEN, body)
        self.assertEqual(
            self.boxes[0].calls[-2:], [("ap-build", "install"), ("ap-build", "test")]
        )
        self.assertTrue(self.boxes[0].closed)

        view = self.run_view()
        self.assertEqual(view["status"], "pr_opened")
        self.assertEqual(view["pull_request"]["number"], 90)
        self.assertEqual(view["steps"], 4)

    def test_tests_red_opens_no_pull_request_and_says_what_it_tried(self):
        self.tests_pass = False

        result = self.fix(self.fixing())

        self.assertEqual(result["status"], "no_pr")
        self.assertIn("tests fail", result["reason"])
        self.assertIn("FAILED tests/test_x.py", result["tests"])
        self.assertEqual(
            [t["tool"] for t in result["tried"]][:2], ["read_file", "patch_file"]
        )
        self.assertEqual(self.opened, [])
        self.assertEqual(git(self.repo, "branch", "--list", "bugfix/*"), "")
        self.assertEqual(self.run_view()["status"], "no_pr")

    def test_a_spent_budget_opens_no_pull_request(self):
        fake = FakeProvider()
        fake.steps = [fake.call("list_files") for _ in range(5)]

        result = self.fix(fake, Budget(steps=2))

        self.assertEqual(result["status"], "no_pr")
        self.assertIn("2 turns", result["reason"])
        self.assertEqual(self.opened, [])

    def test_no_change_opens_no_pull_request(self):
        fake = FakeProvider()
        fake.steps = [fake.call("finish", summary="nothing wrong")]

        result = self.fix(fake)

        self.assertEqual(result["status"], "no_pr")
        self.assertIn("changed nothing", result["reason"])

    def test_tokens_count_against_the_organization(self):
        from app.repositories.ai import AiStore

        self.fix(self.fixing())

        with self.app.state.db.session() as s:
            used = AiStore(s, self.app.state.sealer).usage(self.org["id"])

        self.assertEqual((used.input_tokens, used.output_tokens), (400, 200))

    def test_the_transcript_is_kept_with_secrets_masked(self):
        self.fix(self.fixing())

        res = self.client.get(f"{BASE}/{self.job_id}/transcript", headers=self.h())
        entries = res.json()["entries"]

        self.assertEqual(res.status_code, 200)
        self.assertEqual(entries[1]["role"], "assistant")
        self.assertEqual(entries[2]["tool"], "read_file")
        self.assertNotIn(TOKEN, res.text)

    def test_a_cancelled_run_stops_and_opens_nothing(self):
        from app.repositories.ai_fix import AiFixRuns

        fake = FakeProvider()

        def cancel_then_list(conversation):
            with self.app.state.db.session() as s:
                AiFixRuns(s).cancel(self.job_id)
                s.commit()

            return fake.call("list_files")

        fake.steps = [cancel_then_list, fake.call("finish", summary="s")]

        result = self.fix(fake)

        self.assertEqual(result["status"], "cancelled")
        self.assertEqual(self.opened, [])
        self.assertEqual(self.run_view()["status"], "cancelled")

    def test_the_cancel_route_needs_app_flow(self):
        self.enable_ai()
        job_id = self.start().json()["job_id"]

        res = self.client.post(f"{BASE}/{job_id}/cancel", headers=self.h())

        self.assertEqual(res.json()["cancel_requested"], True)
        self.role("viewer")
        self.assertEqual(
            self.client.post(f"{BASE}/{job_id}/cancel", headers=self.h()).status_code,
            403,
        )

    def test_a_provider_error_ends_the_run_without_a_pull_request(self):
        fake = FakeProvider(steps=[AIProviderError("bad key", "auth")])

        result = self.fix(fake)

        self.assertEqual(result["status"], "no_pr")
        self.assertIn("auth", result["reason"])
        self.assertEqual(self.opened, [])
