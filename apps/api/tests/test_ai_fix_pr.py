"""Fix with AI on an open fix pull request: the run commits on that pull request's branch and opens no issue, branch or pull request, its CI decides and a red one retries on the same branch, a relock the pull request holds is not refused, and what cannot run is refused with its reason."""

from __future__ import annotations

from action_platform.core.exception import ActionPlatformError
from tests.test_ai_fix import BASE
from tests.test_ai_fix_resume import ResumeCase

BRANCH = "bugfix/20261101-security-npm"
NUMBER = 77


class OnPullRequestCase(ResumeCase):
    def setUp(self):
        super().setUp()
        self.branches[BRANCH] = "sha0"
        self.code.head = BRANCH
        self.open_pull_request()

    def open_pull_request(
        self,
        number: int = NUMBER,
        head: str = BRANCH,
        author: str = "action-platform",
    ) -> None:
        from app.core.db.models import PullRequest
        from app.core.shared.clock import now

        with self.app.state.db.session() as s:
            s.add(
                PullRequest(
                    id=f"pr{number}",
                    app_id="a1",
                    number=number,
                    title="fix(security): bump",
                    url=f"https://github.com/acme/demo/pull/{number}",
                    author=author,
                    head=head,
                    base="main",
                    state="open",
                    draft=False,
                    created_at=now(),
                    updated_at=now(),
                    source="webhook",
                )
            )

    def on_pr(self, number: int = NUMBER) -> dict:
        return {"kind": "security_fix_ai", "pull_request": number}


class RunOnPullRequestTest(OnPullRequestCase):
    def test_the_agent_commits_on_the_branch_and_opens_nothing(self):
        result = self.fix_ci(self.fixing(), self.on_pr())

        self.assertEqual(result["status"], "waiting_ci", result)
        self.assertEqual(result["branch"], BRANCH)
        self.assertEqual(result["pull_request"]["number"], NUMBER)
        self.assertEqual(self.code.issues, [])
        self.assertEqual(self.code.prs, [])
        commit = self.code.commits[0]
        self.assertEqual(
            (commit["branch"], commit["parent"], commit["create"]),
            (BRANCH, "sha0", False),
        )
        self.assertTrue(commit["message"].endswith(f"(#{NUMBER})"))
        self.assertEqual(self.code.labels, [(NUMBER, "ai-fix")])
        view = self.run_view()
        self.assertEqual(view["status"], "waiting_ci")
        self.assertEqual(view["branch"], BRANCH)
        self.assertEqual(view["pull_request"]["number"], NUMBER)
        self.assertIsNone(view["issue"])
        self.assertEqual(
            [e["step"] for e in view["events"]],
            ["analyzing", "on_pull_request", "ci_running"],
        )

    def test_the_brief_names_the_pull_request(self):
        self.fix_ci(self.fixing(), self.on_pr())

        brief = self.run_row().brief or ""
        self.assertIn(f"# Work on top of pull request #{NUMBER}", brief)
        self.assertIn(f"`{BRANCH}`", brief)

    def test_red_ci_retries_on_the_same_branch_and_commits_there(self):
        self.fix_ci(self.fixing(), self.on_pr())
        self.code.checks = "failure"

        self.assertEqual(self.check()["status"], "attempt")
        result = self.run_attempt(self.repairing())

        self.assertEqual(result["status"], "waiting_ci", result)
        commit = self.code.commits[-1]
        self.assertEqual((commit["branch"], commit["create"]), (BRANCH, False))
        self.assertIn(f"(#{NUMBER})", commit["message"])
        self.assertEqual(self.code.prs, [])

    def test_a_merged_pull_request_ends_the_run(self):
        self.fix_ci(self.fixing(), self.on_pr())
        self.code.state = "merged"

        self.assertEqual(self.check()["status"], "ready")

    def run_row(self):
        from app.core.db.models import AiFixRun

        with self.app.state.db.session() as s:
            row = s.get(AiFixRun, self.job_id)
            s.expunge(row)

            return row


class DedupeOnPullRequestTest(OnPullRequestCase):
    def test_a_second_start_on_the_pull_request_answers_its_run(self):
        self.fix_ci(self.fixing(), self.on_pr())

        again = self.start(self.on_pr())

        self.assertEqual(again.status_code, 202, again.text)
        self.assertEqual(again.json()["job_id"], self.job_id)

    def test_the_whole_app_fix_is_another_target(self):
        self.fix_ci(self.fixing(), self.on_pr())

        other = self.start()

        self.assertEqual(other.status_code, 202, other.text)
        self.assertNotEqual(other.json()["job_id"], self.job_id)

    def test_another_pull_request_is_another_target(self):
        self.open_pull_request(78, "bugfix/20261102-security-pypi")
        self.fix_ci(self.fixing(), self.on_pr())

        other = self.start(self.on_pr(78))

        self.assertEqual(other.status_code, 202, other.text)
        self.assertNotEqual(other.json()["job_id"], self.job_id)


class RelockTest(OnPullRequestCase):
    def test_a_transitive_fix_runs_on_the_pull_request_that_holds_the_lockfile(self):
        self.enable_ai()
        self.transitive()

        self.assertEqual(self.start(self.on_pr()).status_code, 202)

    def test_without_the_pull_request_the_relock_is_refused_naming_it(self):
        self.enable_ai()
        self.transitive()

        res = self.start()

        self.assertEqual(res.status_code, 409, res.text)
        self.assertIn("cannot regenerate lockfiles", res.text)
        self.assertIn(f"#{NUMBER}", res.text)
        self.assertIn("`pull_request`", res.text)


class RefusalTest(OnPullRequestCase):
    def test_a_pull_request_that_is_not_an_open_fix_of_the_app_is_refused(self):
        self.enable_ai()

        res = self.start(self.on_pr(404))

        self.assertEqual(res.status_code, 409, res.text)
        self.assertIn("not an open fix pull request", res.text)

    def test_a_feature_pull_request_is_not_a_fix(self):
        self.enable_ai()
        self.open_pull_request(79, "feature/12-search")

        self.assertEqual(self.start(self.on_pr(79)).status_code, 409)

    def test_a_ci_fix_takes_no_pull_request(self):
        self.enable_ai()

        res = self.start({"kind": "ci_fix_ai", "run": 7, "pull_request": NUMBER})

        self.assertEqual(res.status_code, 422, res.text)

    def test_sandbox_mode_opens_its_own_pull_request_and_refuses(self):
        self.mode = "sandbox"
        self.enable_ai()
        self.sandbox_ready(True)

        res = self.client.post(BASE, json=self.on_pr(), headers=self.h())

        self.assertEqual(res.status_code, 409, res.text)
        self.assertIn("CI mode", res.text)

    def test_a_pull_request_closed_since_fails_the_run_with_the_reason(self):
        self.code.state = "closed"

        with self.assertRaisesRegex(ActionPlatformError, "is closed, not open"):
            self.fix_ci(self.fixing(), self.on_pr())

        self.assertEqual(self.run_view()["status"], "failed")
        self.assertEqual(self.code.commits, [])

    def test_a_branch_that_is_gone_fails_the_run_with_the_reason(self):
        del self.branches[BRANCH]

        with self.assertRaisesRegex(ActionPlatformError, "is not on"):
            self.fix_ci(self.fixing(), self.on_pr())

        self.assertEqual(self.code.commits, [])

    def test_a_branch_git_flow_refuses_fails_the_run_before_the_agent(self):
        self.code.head = "dependabot/npm_and_yarn/x-1.2.3"
        self.branches[self.code.head] = "sha0"
        self.open_pull_request(80, self.code.head, "dependabot[bot]")

        result = self.fix_ci(self.fixing(), self.on_pr(80))

        self.assertEqual(result["status"], "failed", result)
        self.assertIn("is not git-flow", result["reason"])
        self.assertEqual(self.code.commits, [])
        self.assertEqual(self.run_view()["status"], "failed")
