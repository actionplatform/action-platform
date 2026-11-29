"""Fix with AI in CI mode: the gate that needs no sandbox, the mode setting, the refusal of a fix that needs a relock, one active run per app and target, and the job on scripted sessions — files read and written through the code host, an issue, a commit on `bugfix/<issue>-<slug>`, a labelled draft pull request, then waiting on the app's CI or unverified without one."""

from __future__ import annotations

import json
from pathlib import Path
from unittest import mock

from action_platform.core.context import CommitRow, IssueRef, PRRef
from action_platform.providers.ai import FakeProvider
from tests.test_ai_fix import BASE, TOKEN, AiFixCase

FILES = {
    "platform.toml": '[project]\nname = "demo"\nlanguage = "node"\n',
    "src.js": "module.exports = (a, b) => a - b\n",
    ".env": "TOKEN=abc\n",
}


class CodeHost:
    """A code host answering through its API: a tree per commit, issues, commits and draft pull requests recorded."""

    def __init__(self, files: dict[str, str]) -> None:
        self.trees: dict[str, dict[str, str]] = {"sha0": dict(files)}
        self.issues: list[tuple[str, str]] = []
        self.commits: list[dict] = []
        self.prs: list[dict] = []
        self.labels: list[tuple[int, str]] = []
        self.label_ok = True
        self.subjects: dict[str, list[str]] = {}

    def detect(self, url: str) -> bool:
        return True

    def tree(self, repo: str, ref: str) -> list[str]:
        return sorted(self.trees[ref])

    def archive(self, repo: str, ref: str, dest: Path) -> None:
        for path, text in self.trees[ref].items():
            (dest / path).parent.mkdir(parents=True, exist_ok=True)
            (dest / path).write_text(text, encoding="utf-8")

    def file(self, repo: str, ref: str, path: str) -> str | None:
        return self.trees[ref].get(path)

    def listing(self, repo: str, ref: str, path: str) -> list[str]:
        return [p for p in self.trees[ref] if p.rpartition("/")[0] == path]

    def commits(self, repo, ref, limit=50, path=None) -> list[CommitRow]:
        return []

    def compare(self, repo: str, base: str, head: str) -> list[CommitRow]:
        return [
            CommitRow(sha=f"c{n}", subject=s, author=None, date=None)
            for n, s in enumerate(self.subjects.get(head, []))
        ]

    def tags(self, repo: str) -> list:
        return []

    def commit_files(
        self, branch, parent, message, files, added=frozenset(), create=False
    ) -> str:
        sha = f"sha{len(self.trees)}"
        self.trees[sha] = {**self.trees[parent], **files}
        self.subjects.setdefault(branch, []).append(message)
        self.commits.append(
            {
                "branch": branch,
                "parent": parent,
                "message": message,
                "files": dict(files),
                "added": set(added),
                "create": create,
            }
        )

        return sha

    def tag_commit(self, tag: str, sha: str, message: str) -> None:
        return None

    def create_issue(self, repo, title, body, labels=None) -> IssueRef:
        self.issues.append((title, body))

        return IssueRef(number=12, url="https://github.com/acme/demo/issues/12")

    def open_pr(self, ctx, base, head, title, body, draft=False) -> PRRef:
        self.prs.append(
            {"base": base, "head": head, "title": title, "body": body, "draft": draft}
        )

        return PRRef(number=90, url="https://github.com/acme/demo/pull/90")

    def label_pull_request(self, repo, number, label, color="", description=""):
        self.labels.append((number, label))

        return self.label_ok


class CiModeCase(AiFixCase):
    def setUp(self):
        super().setUp()
        self.mode = "ci"
        self.branches = {"main": "sha0"}
        self.code = CodeHost(FILES)
        refs = mock.patch(
            "app.services.ai_fix.ci_mode.host_refs",
            side_effect=lambda url, creds: mock.Mock(
                default_branch="main", branches=self.branches
            ),
        )
        refs.start()
        self.addCleanup(refs.stop)

    def enable_ai(self, limit: int = 0) -> None:
        super().enable_ai(limit)
        self.sandbox_ready(False)

    def fix_ci(self, fake: FakeProvider, body: dict | None = None) -> dict:
        from app.core.db.models import Job
        from app.repositories.workspace.source import get_registry
        from app.services.ai_fix import AiFix

        self.enable_ai()
        res = self.start(body)
        self.assertEqual(res.status_code, 202, res.text)
        job_id = res.json()["job_id"]

        with self.app.state.db.session() as s:
            payload = json.loads(s.get(Job, job_id).payload)

        self.job_id = job_id

        return AiFix(
            self.app.state.db,
            self.app.state.sealer,
            get_registry(),
            provider=fake,
            public_url="https://ap.example",
            hosts=lambda credentials, repo: self.code,
        ).run(job_id, {**payload, "job_id": job_id})

    @staticmethod
    def fixing() -> FakeProvider:
        fake = FakeProvider()
        fake.steps = [
            fake.call("read_file", path="src.js"),
            fake.call("patch_file", path="src.js", old="a - b", new="a + b"),
            fake.call("finish", summary=f"add() subtracted. Token seen: {TOKEN}"),
        ]

        return fake

    def transitive(self) -> None:
        from app.core.db.models import VulnerabilityFinding
        from app.core.shared.clock import now

        with self.app.state.db.session() as s:
            s.add(
                VulnerabilityFinding(
                    id="f1",
                    app_id="a1",
                    ref_kind="branch",
                    ref_name="main",
                    ref="main",
                    ecosystem="npm",
                    package="follow-redirects",
                    package_version="1.15.5",
                    direct=False,
                    vuln_id="GHSA-cxjh-pqwp-8mfp",
                    osv_id="GHSA-cxjh-pqwp-8mfp",
                    severity="medium",
                    fix="1.15.6",
                    first_seen_at=now(),
                    last_seen_at=now(),
                )
            )


class ModeSettingTest(CiModeCase):
    def put(self, **body):
        base = {"enabled": True, "provider": "xai", "api_key": "xai-test-key"}

        return self.client.put(
            "/api/v1/settings/ai", json={**base, **body}, headers=self.h()
        )

    def test_ci_is_the_default_mode(self):
        res = self.client.get("/api/v1/settings/ai", headers=self.h())

        self.assertEqual(res.json()["mode"], "ci")

    def test_sandbox_mode_is_refused_while_no_sandbox_is_ready(self):
        self.sandbox_ready(False)

        res = self.put(mode="sandbox")

        self.assertEqual(res.status_code, 400, res.text)
        self.assertIn("sandbox mode needs a ready sandbox", res.text)
        self.assertIn("tcp://sandbox:2375 does not answer", res.text)

    def test_sandbox_mode_is_chosen_once_a_sandbox_is_ready(self):
        self.sandbox_ready(True)

        self.assertEqual(self.put(mode="sandbox").json()["mode"], "sandbox")
        self.sandbox_ready(False)
        self.assertEqual(self.put(model="").json()["mode"], "sandbox")
        self.assertEqual(self.put(mode="ci").json()["mode"], "ci")


class GateTest(CiModeCase):
    def test_ci_mode_starts_while_no_sandbox_is_ready(self):
        self.enable_ai()

        res = self.start()

        self.assertEqual(res.status_code, 202, res.text)
        self.assertEqual(res.json()["mode"], "ci")
        self.assertEqual(self.run_view_of(res.json()["job_id"])["mode"], "ci")

    def test_ci_mode_still_needs_ai_on_and_a_key(self):
        self.assertEqual(self.start().status_code, 409)

    def test_sandbox_mode_still_needs_a_ready_sandbox(self):
        self.mode = "sandbox"
        self.enable_ai()

        res = self.start()

        self.assertEqual(res.status_code, 409, res.text)
        self.assertIn("in sandbox mode", res.text)
        self.assertIn("CI mode needs no sandbox", res.text)

    def test_a_fix_that_needs_a_relock_is_refused_pointing_to_open_fix_pr(self):
        self.enable_ai()
        self.transitive()

        res = self.start()

        self.assertEqual(res.status_code, 409, res.text)
        self.assertIn("cannot regenerate lockfiles", res.text)
        self.assertIn("follow-redirects 1.15.5", res.text)
        self.assertIn("Open fix PR", res.text)
        self.assertNotIn("sandbox mode", res.text)

    def test_the_relock_refusal_names_sandbox_mode_when_a_sandbox_is_ready(self):
        self.enable_ai()
        self.sandbox_ready(True)
        self.transitive()

        res = self.start()

        self.assertEqual(res.status_code, 409, res.text)
        self.assertIn("or Fix with AI in sandbox mode", res.text)

    def test_an_accepted_risk_needs_no_relock(self):
        from app.core.db.models import AcceptedRisk
        from app.core.shared.clock import now

        self.enable_ai()
        self.transitive()

        with self.app.state.db.session() as s:
            s.add(
                AcceptedRisk(
                    id="r1",
                    project_id="p1",
                    app_id=None,
                    vuln_id="GHSA-cxjh-pqwp-8mfp",
                    reason="not reachable",
                    created_at=now(),
                )
            )

        self.assertEqual(self.start().status_code, 202)

    def run_view_of(self, job_id: str) -> dict:
        return self.client.get(f"{BASE}/{job_id}", headers=self.h()).json()


class DedupeTest(CiModeCase):
    def test_a_second_start_answers_the_run_that_waits_on_ci(self):
        self.fix_ci(self.fixing())

        again = self.start()

        self.assertEqual(again.status_code, 202, again.text)
        self.assertEqual(again.json()["job_id"], self.job_id)
        self.assertEqual(again.json()["status"], "waiting_ci")

    def test_an_ended_run_frees_its_target(self):
        from app.core.db.models import Job

        self.fix_ci(self.fixing())

        with self.app.state.db.session() as s:
            s.get(Job, self.job_id).status = "done"
        self.client.post(f"{BASE}/{self.job_id}/cancel", headers=self.h())

        again = self.start().json()

        self.assertNotEqual(again["job_id"], self.job_id)
        self.assertEqual(again["status"], "queued")

    def test_the_database_keeps_one_active_run_per_app_and_target(self):
        from sqlalchemy.exc import IntegrityError

        from app.repositories.ai_fix import AiFixRuns

        payload = {
            "organization_id": self.org["id"],
            "app_id": "a1",
            "kind": "security_fix_ai",
            "target": "security",
            "mode": "ci",
        }

        with self.app.state.db.session() as s:
            AiFixRuns(s).queued("j1", payload)
            s.commit()

        with self.assertRaises(IntegrityError), self.app.state.db.session() as s:
            AiFixRuns(s).queued("j2", payload)
            s.commit()

    def test_a_job_queued_in_a_race_joins_the_active_run(self):
        from app.repositories.workspace.source import get_registry
        from app.services.ai_fix import AiFix

        self.fix_ci(self.fixing())
        payload = {
            "organization_id": self.org["id"],
            "app_id": "a1",
            "kind": "security_fix_ai",
            "target": "security",
            "mode": "ci",
            "brief": "b",
        }

        result = AiFix(self.app.state.db, self.app.state.sealer, get_registry()).run(
            "j-race", payload
        )

        self.assertEqual(result, {"status": "joined", "job_id": self.job_id})


class RunTest(CiModeCase):
    def test_the_fix_lands_as_a_labelled_draft_pull_request_and_waits_on_ci(self):
        result = self.fix_ci(self.fixing())

        self.assertEqual(result["status"], "waiting_ci", result)
        self.assertEqual(result["branch"], "bugfix/12-ai-security")
        self.assertEqual(result["files"], ["src.js"])
        title, issue_body = self.code.issues[0]
        self.assertIn("Fix with AI", title)
        self.assertNotIn(TOKEN, issue_body)
        commit = self.code.commits[0]
        self.assertEqual(
            (commit["branch"], commit["parent"], commit["create"]),
            ("bugfix/12-ai-security", "sha0", True),
        )
        self.assertEqual(
            commit["message"],
            "fix(security): fix the vulnerabilities of demo the dependency bump leaves (#12)",
        )
        self.assertEqual(
            commit["files"], {"src.js": "module.exports = (a, b) => a + b\n"}
        )
        pr = self.code.prs[0]
        self.assertTrue(pr["draft"])
        self.assertEqual((pr["base"], pr["head"]), ("main", "bugfix/12-ai-security"))
        self.assertIn("Closes #12", pr["body"])
        self.assertIn("ran nothing", pr["body"])
        self.assertIn("The app's CI tests this pull request", pr["body"])
        self.assertIn(
            f"https://ap.example/projects/p1/apps/a1/ai-fix/{self.job_id}", pr["body"]
        )
        self.assertNotIn(TOKEN, pr["body"])
        self.assertEqual(self.code.labels, [(90, "ai-fix")])

        view = self.run_view()
        self.assertEqual(view["status"], "waiting_ci")
        self.assertEqual(view["mode"], "ci")
        self.assertEqual(view["head_sha"], "sha1")
        self.assertEqual(view["attempt"], 1)
        self.assertEqual(view["max_attempts"], 3)
        self.assertEqual(view["issue"]["number"], 12)
        self.assertEqual(view["pull_request"]["number"], 90)
        self.assertIsNone(view["finished_at"])
        self.assertEqual(
            [e["step"] for e in view["events"]],
            ["analyzing", "pr_opened", "ci_running"],
        )

    def test_the_agent_has_file_tools_and_no_command(self):
        fake = self.fixing()

        self.fix_ci(fake)

        names = sorted(t.name for t in fake.tools[0])
        self.assertEqual(
            names,
            [
                "finish",
                "list_files",
                "patch_file",
                "read_file",
                "search",
                "write_file",
            ],
        )

    def test_a_file_that_holds_secrets_is_never_read(self):
        fake = FakeProvider()
        fake.steps = [
            fake.call("read_file", path=".env"),
            fake.call("list_files"),
            fake.call("finish", summary="nothing"),
        ]

        self.fix_ci(fake)

        transcript = self.client.get(
            f"{BASE}/{self.job_id}/transcript", headers=self.h()
        ).text
        self.assertIn("may hold secrets", transcript)
        self.assertNotIn("TOKEN=abc", transcript)

    def test_without_ci_the_draft_says_it_was_not_tested(self):
        with mock.patch(
            "app.services.ai_fix.ci_mode.CiService.kind_of", return_value="none"
        ):
            result = self.fix_ci(self.fixing())

        self.assertEqual(result["status"], "unverified")
        self.assertTrue(self.code.prs[0]["draft"])
        self.assertIn("Not tested", self.code.prs[0]["body"])
        view = self.run_view()
        self.assertEqual(view["status"], "unverified")
        self.assertIsNotNone(view["finished_at"])
        self.assertEqual(view["events"][-1]["step"], "unverified")

    def test_a_label_the_token_may_not_create_is_tolerated(self):
        self.code.label_ok = False

        self.assertEqual(self.fix_ci(self.fixing())["status"], "waiting_ci")

    def test_no_change_opens_no_issue_and_no_pull_request(self):
        fake = FakeProvider()
        fake.steps = [fake.call("finish", summary="the fix needs a relock")]

        result = self.fix_ci(fake)

        self.assertEqual(result["status"], "no_pr")
        self.assertIn("changed nothing", result["reason"])
        self.assertEqual((self.code.issues, self.code.prs), ([], []))

    def test_a_git_flow_audit_that_fails_opens_no_pull_request(self):
        with mock.patch(
            "app.services.ai_fix.ci_mode.audit",
            return_value=mock.Mock(problems=["commit 'x' is not Conventional"]),
        ):
            result = self.fix_ci(self.fixing())

        self.assertEqual(result["status"], "failed")
        self.assertIn("git-flow audit", result["reason"])
        self.assertEqual(self.code.prs, [])
        self.assertEqual(self.run_view()["status"], "failed")

    def test_a_host_without_the_api_fails_with_the_reason(self):
        from action_platform.core.exception import ActionPlatformError

        self.code = mock.Mock(spec=["open_pr"])

        with self.assertRaises(ActionPlatformError) as raised:
            self.fix_ci(self.fixing())

        self.assertIn("use sandbox mode", str(raised.exception))
        self.assertEqual(self.run_view()["status"], "failed")

    def test_cancelling_a_run_waiting_on_ci_ends_it_and_leaves_the_draft(self):
        self.fix_ci(self.fixing())

        res = self.client.post(f"{BASE}/{self.job_id}/cancel", headers=self.h())

        self.assertEqual(res.json()["status"], "cancelled")
        self.assertEqual(self.run_view()["pull_request"]["number"], 90)

    def test_tokens_count_against_the_organization(self):
        from app.repositories.ai import AiStore

        self.fix_ci(self.fixing())

        with self.app.state.db.session() as s:
            used = AiStore(s, self.app.state.sealer).usage(self.org["id"])

        self.assertEqual((used.input_tokens, used.output_tokens), (300, 150))
