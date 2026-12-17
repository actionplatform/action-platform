"""App › CI: CI servers of the organization, the app's link to one, and the runs imported from it."""

from __future__ import annotations

import unittest
from datetime import datetime, timezone
from unittest import mock

from action_platform.core.context import Run
from action_platform.core.exception import ProviderError
from tests.support import ServerRunner
from tests.test_access import GateCase

try:
    from fastapi.testclient import TestClient
except ImportError:
    TestClient = None


RUNS = [
    Run(
        number=7,
        status="success",
        url="https://ci.acme.io/job/app/7/",
        branch="main",
        sha="abc",
        trigger="push",
        started_at=datetime(2026, 9, 17, 10, 0, tzinfo=timezone.utc),
        duration_ms=12_000,
        name="#7",
    ),
    Run(number=6, status="failure", branch="main"),
]


@unittest.skipUnless(TestClient, "fastapi is not installed")
class CiTest(GateCase):
    def add_jenkins(self) -> str:
        res = self.client.post(
            "/api/v1/ci-hosts",
            json={
                "kind": "jenkins",
                "base_url": "https://ci.acme.io/",
                "token": "tok",
                "username": "ada",
            },
            headers=self.h(),
        )
        self.assertEqual(res.status_code, 201, res.text)

        return res.json()["id"]

    def test_ci_hosts_are_listed_and_removed(self):
        host_id = self.add_jenkins()
        listed = self.client.get("/api/v1/ci-hosts", headers=self.h()).json()

        self.assertEqual(
            [(h["kind"], h["name"], h["base_url"]) for h in listed],
            [("jenkins", "Jenkins", "https://ci.acme.io")],
        )
        self.assertNotIn("token", listed[0])

        res = self.client.delete(f"/api/v1/ci-hosts/{host_id}", headers=self.h())
        self.assertEqual(res.status_code, 204)
        self.assertEqual(
            self.client.get("/api/v1/ci-hosts", headers=self.h()).json(), []
        )

    def test_a_host_without_its_runner_plugin_says_so(self):
        self.add_jenkins()

        with mock.patch(
            "action_platform.providers.ci.factory.module.load_ci_runners",
            return_value={},
        ):
            listed = self.client.get("/api/v1/ci-hosts", headers=self.h()).json()

        self.assertIn("install apx-jenkins", listed[0]["problem"])

    def test_a_host_with_its_runner_plugin_has_no_problem(self):
        self.add_jenkins()
        listed = self.client.get("/api/v1/ci-hosts", headers=self.h()).json()

        self.assertIsNone(listed[0]["problem"])

    def test_unknown_kind_and_missing_token_are_refused(self):
        for body in (
            {"kind": "teamcity", "base_url": "https://x", "token": "t"},
            {"kind": "jenkins", "base_url": "https://x", "token": " "},
            {"kind": "jenkins", "base_url": "", "token": "t"},
        ):
            res = self.client.post("/api/v1/ci-hosts", json=body, headers=self.h())
            self.assertEqual(res.status_code, 400, res.text)

    def test_test_reaches_the_server_with_the_sealed_token(self):
        host_id = self.add_jenkins()

        with mock.patch.object(ServerRunner, "test", autospec=True) as call:
            res = self.client.post(f"/api/v1/ci-hosts/{host_id}/test", headers=self.h())

        self.assertEqual(res.json(), {"ok": True, "error": None})
        runner = call.call_args.args[0]
        self.assertEqual(
            (runner.base_url, runner.username, runner.token),
            ("https://ci.acme.io", "ada", "tok"),
        )

        with mock.patch.object(ServerRunner, "test") as call:
            call.side_effect = ProviderError("GET … → 401: bad token")
            res = self.client.post(f"/api/v1/ci-hosts/{host_id}/test", headers=self.h())

        self.assertFalse(res.json()["ok"])
        self.assertIn("401", res.json()["error"])

    def test_link_sync_and_read(self):
        self.register()
        host_id = self.add_jenkins()
        base = "/api/v1/projects/p1/apps/a1/ci"

        before = self.client.get(base, headers=self.h()).json()
        self.assertEqual(
            before["link"],
            {"kind": "none", "ci_host_id": None, "job": "", "deploys": False},
        )
        self.assertEqual(before["runs"], [])

        res = self.client.put(
            base, json={"ci_host_id": host_id, "job": "team/app/main"}, headers=self.h()
        )
        self.assertEqual(res.status_code, 200, res.text)
        self.assertEqual(
            res.json(),
            {
                "kind": "jenkins",
                "ci_host_id": host_id,
                "job": "team/app/main",
                "deploys": False,
            },
        )

        with mock.patch("tests.support.ServerRunner.runs", return_value=RUNS) as runs:
            res = self.client.post(f"{base}/sync", headers=self.h())

        self.assertEqual(res.status_code, 200, res.text)
        self.assertEqual(runs.call_args.args[0], "team/app/main")
        body = res.json()
        self.assertIsNone(body["error"])
        self.assertEqual([r["number"] for r in body["runs"]], [7, 6])
        self.assertEqual(body["runs"][0]["status"], "success")
        self.assertEqual(body["runs"][0]["source"], "jenkins")
        self.assertEqual(body["runs"][0]["duration_ms"], 12_000)

        with mock.patch(
            "tests.support.ServerRunner.runs",
            return_value=[Run(number=7, status="failure", branch="main")],
        ):
            self.client.post(f"{base}/sync", headers=self.h())

        after = self.client.get(base, headers=self.h()).json()
        self.assertEqual(
            [(r["number"], r["status"]) for r in after["runs"]],
            [(7, "failure"), (6, "failure")],
        )

    def test_runs_filter_to_the_given_branches_and_shas(self):
        self.register()
        host_id = self.add_jenkins()
        base = "/api/v1/projects/p1/apps/a1/ci"
        self.client.put(
            base, json={"ci_host_id": host_id, "job": "team/app/main"}, headers=self.h()
        )
        found = [
            Run(number=1, status="success", branch="v1.0.0", sha="aaa"),
            Run(number=2, status="success", branch="main", sha="bbb"),
            Run(number=3, status="success", branch="main", sha="ccc"),
        ]

        with mock.patch("tests.support.ServerRunner.runs", return_value=found):
            self.client.post(f"{base}/sync", headers=self.h())

        body = self.client.get(
            base, params=[("ref", "v1.0.0"), ("sha", "ccc")], headers=self.h()
        ).json()

        self.assertEqual([r["number"] for r in body["runs"]], [3, 1])
        self.assertEqual(body["total"], 2)

        none = self.client.get(base, params=[("ref", "nope")], headers=self.h()).json()
        self.assertEqual((none["runs"], none["total"]), ([], 0))

    def test_sync_reports_the_provider_error(self):
        self.register()
        host_id = self.add_jenkins()
        base = "/api/v1/projects/p1/apps/a1/ci"
        self.client.put(
            base, json={"ci_host_id": host_id, "job": "app"}, headers=self.h()
        )

        with mock.patch(
            "tests.support.ServerRunner.runs",
            side_effect=ProviderError("cannot reach https://ci.acme.io: refused"),
        ):
            res = self.client.post(f"{base}/sync", headers=self.h())

        self.assertEqual(res.status_code, 200)
        self.assertIn("cannot reach", res.json()["error"])

    def test_unknown_ci_host_cannot_be_linked(self):
        self.register()
        res = self.client.put(
            "/api/v1/projects/p1/apps/a1/ci",
            json={"ci_host_id": "nope", "job": "x"},
            headers=self.h(),
        )
        self.assertEqual(res.status_code, 404)

    def test_github_source_host_means_github_actions(self):
        from app.core.db.models import App, SourceHost

        self.register()
        with self.app.state.db.session() as s:
            s.add(
                SourceHost(
                    id="h1",
                    organization_id=self.org["id"],
                    kind="github",
                    name="GitHub",
                    auth_kind="token",
                    token_encrypted=self.app.state.sealer.seal("ghp_secret"),
                )
            )
            s.get(App, "a1").source_host_id = "h1"

        link = self.client.get(
            "/api/v1/projects/p1/apps/a1/ci", headers=self.h()
        ).json()["link"]
        self.assertEqual(link["kind"], "github_actions")

        with mock.patch(
            "action_platform.providers.ci.github_actions.CIGithubActions.runs",
            return_value=[Run(number=17_640_312_055, status="success")],
        ) as runs:
            res = self.client.post(
                "/api/v1/projects/p1/apps/a1/ci/sync", headers=self.h()
            )

        self.assertEqual(res.json()["runs"][0]["source"], "github_actions")
        self.assertEqual(res.json()["runs"][0]["number"], 17_640_312_055)
        self.assertEqual(runs.call_args.args[0], "")

    def test_sync_reads_every_deploy_job_and_the_code_host_newest_first(self):
        from action_platform.core.targets import TargetSpec
        from app.core.db.models import App, SourceHost

        self.register()
        host_id = self.add_jenkins()
        base = "/api/v1/projects/p1/apps/a1/ci"
        self.client.put(base, json={"ci_host_id": host_id, "job": ""}, headers=self.h())

        with self.app.state.db.session() as s:
            s.add(
                SourceHost(
                    id="h1",
                    organization_id=self.org["id"],
                    kind="github",
                    name="GitHub",
                    auth_kind="token",
                    token_encrypted=self.app.state.sealer.seal("ghp_secret"),
                )
            )
            s.get(App, "a1").source_host_id = "h1"

        targets = [
            TargetSpec(
                name=f"{job}-prod",
                kind="jenkins",
                run_by="jenkins",
                stages=("prod",),
                options={"job": f"etl/{job}"},
            )
            for job in ("fiscal-daily", "cnpj-monthly")
        ]
        builds = {
            "etl/fiscal-daily": [
                Run(
                    number=7,
                    status="failure",
                    started_at=datetime(2026, 12, 6, 3, 0, tzinfo=timezone.utc),
                )
            ],
            "etl/cnpj-monthly": [
                Run(
                    number=7,
                    status="success",
                    started_at=datetime(2026, 12, 1, 3, 0, tzinfo=timezone.utc),
                )
            ],
        }

        with (
            mock.patch(
                "app.services.ci.service.CiService.targets_of", return_value=targets
            ),
            mock.patch(
                "tests.support.ServerRunner.runs",
                side_effect=lambda job, limit: builds[job],
            ),
            mock.patch(
                "action_platform.providers.ci.github_actions.CIGithubActions.runs",
                return_value=[
                    Run(
                        number=46_277_559_990,
                        status="success",
                        started_at=datetime(2026, 11, 29, tzinfo=timezone.utc),
                    )
                ],
            ),
        ):
            res = self.client.post(f"{base}/sync", headers=self.h())

        self.assertEqual(res.status_code, 200, res.text)
        body = res.json()
        self.assertIsNone(body["error"])
        self.assertEqual(
            [(r["source"], r["job"], r["number"], r["status"]) for r in body["runs"]],
            [
                ("jenkins", "etl/fiscal-daily", 7, "failure"),
                ("jenkins", "etl/cnpj-monthly", 7, "success"),
                ("github_actions", "", 46_277_559_990, "success"),
            ],
        )

        only = self.client.get(
            base, params={"source": "github_actions"}, headers=self.h()
        ).json()
        self.assertEqual([r["source"] for r in only["runs"]], ["github_actions"])


@unittest.skipUnless(TestClient, "fastapi is not installed")
class CiStartTest(GateCase):
    def test_run_starts_the_job_and_imports(self):
        from action_platform.core.context import RunRef
        from app.core.db.models import App, SourceHost

        self.register()
        with self.app.state.db.session() as s:
            s.add(
                SourceHost(
                    id="h1",
                    organization_id=self.org["id"],
                    kind="gitlab",
                    name="GitLab",
                    auth_kind="token",
                    token_encrypted=self.app.state.sealer.seal("glpat"),
                )
            )
            s.get(App, "a1").source_host_id = "h1"

        with (
            mock.patch(
                "action_platform.providers.ci.gitlab_ci.CIGitlab.start",
                return_value=RunRef(id="77", url="https://gl/p/77"),
            ) as start,
            mock.patch(
                "action_platform.providers.ci.gitlab_ci.CIGitlab.runs",
                return_value=[Run(number=77, status="queued", branch="main")],
            ),
        ):
            res = self.client.post(
                "/api/v1/projects/p1/apps/a1/ci/run",
                json={"ref": "main"},
                headers=self.h(),
            )

        self.assertEqual(res.status_code, 202, res.text)
        self.assertEqual(
            res.json(), {"id": "77", "url": "https://gl/p/77", "ref": "main"}
        )
        self.assertEqual(start.call_args.args[1], "main")
        runs = self.client.get(
            "/api/v1/projects/p1/apps/a1/ci", headers=self.h()
        ).json()
        self.assertEqual(runs["link"]["kind"], "gitlab_ci")
        self.assertEqual(runs["runs"][0]["number"], 77)

        empty = self.client.post(
            "/api/v1/projects/p1/apps/a1/ci/run", json={"ref": " "}, headers=self.h()
        )
        self.assertEqual(empty.status_code, 400)

    def test_cancel_and_retry_ask_the_ci_and_answer_the_run(self):
        from action_platform.core.context import RunRef
        from app.core.db.models import App, SourceHost

        self.register()
        with self.app.state.db.session() as s:
            s.add(
                SourceHost(
                    id="h1",
                    organization_id=self.org["id"],
                    kind="gitlab",
                    name="GitLab",
                    auth_kind="token",
                    token_encrypted=self.app.state.sealer.seal("glpat"),
                )
            )
            s.get(App, "a1").source_host_id = "h1"

        base = "/api/v1/projects/p1/apps/a1/ci/runs/41"

        with (
            mock.patch(
                "action_platform.providers.ci.gitlab_ci.CIGitlab.cancel"
            ) as cancel,
            mock.patch(
                "action_platform.providers.ci.gitlab_ci.CIGitlab.retry",
                return_value=RunRef(id="41", url="https://gl/p/41"),
            ) as retry,
        ):
            stopped = self.client.post(f"{base}/cancel", headers=self.h())
            again = self.client.post(f"{base}/retry", headers=self.h())

        self.assertEqual(stopped.status_code, 202, stopped.text)
        self.assertEqual(
            stopped.json(),
            {"number": 41, "job": "", "action": "cancel", "url": None},
        )
        self.assertEqual(again.status_code, 202, again.text)
        self.assertEqual(
            again.json(),
            {"number": 41, "job": "", "action": "retry", "url": "https://gl/p/41"},
        )
        self.assertEqual(cancel.call_args.args, ("", 41))
        self.assertEqual(retry.call_args.args, ("", 41))

    def test_a_runner_that_cannot_cancel_answers_the_reason(self):
        from app.core.db.models import App, SourceHost

        self.register()
        with self.app.state.db.session() as s:
            s.add(
                SourceHost(
                    id="h1",
                    organization_id=self.org["id"],
                    kind="bitbucket",
                    name="Bitbucket",
                    auth_kind="token",
                    token_encrypted=self.app.state.sealer.seal("bbt"),
                )
            )
            s.get(App, "a1").source_host_id = "h1"

        res = self.client.post(
            "/api/v1/projects/p1/apps/a1/ci/runs/3/cancel", headers=self.h()
        )

        self.assertEqual(res.status_code, 404, res.text)
        self.assertIn("cannot cancel", res.text)


class RetryRulesTest(unittest.TestCase):
    def pipelines(self, branch, refusal):
        from app.services.ci.pipelines import Pipelines

        runner = mock.Mock()
        runner.run.return_value = Run(number=5, status="failure", branch=branch)
        ci = mock.Mock()
        ci.runner_for.return_value = runner
        ci.refusal.return_value = refusal

        return Pipelines(ci, mock.Mock()), runner

    def test_a_caller_who_cannot_release_is_held_to_the_rules_of_starting_a_run(self):
        from app.core.errors import Forbidden

        pipelines, runner = self.pipelines(
            "main", "starting CI on main needs app.release"
        )

        with self.assertRaises(Forbidden):
            pipelines.retry("o1", mock.Mock(), "", 5)

        runner.retry.assert_not_called()

    def test_a_run_without_a_known_branch_needs_app_release(self):
        from app.core.errors import Forbidden

        pipelines, runner = self.pipelines(None, None)

        with self.assertRaises(Forbidden):
            pipelines.retry("o1", mock.Mock(), "", 5)

        runner.retry.assert_not_called()

    def test_a_caller_who_can_release_retries_without_the_rules(self):
        from action_platform.core.context import RunRef

        pipelines, runner = self.pipelines("main", "refused")
        runner.retry.return_value = RunRef(id="5", url="https://ci/5")

        done = pipelines.retry("o1", mock.Mock(), "", 5, releases=True)

        self.assertEqual(done.url, "https://ci/5")
        runner.run.assert_not_called()


class PoolReleaseTest(unittest.TestCase):
    def test_the_request_connection_is_back_in_the_pool_while_the_ci_answers(self):
        from sqlalchemy import create_engine, literal, select
        from sqlalchemy.orm import Session

        from app.services.ci.pipelines import Pipelines

        db = Session(create_engine("sqlite://"))
        db.execute(select(literal(1)))
        held = []
        runner = mock.Mock()
        runner.runs.side_effect = (
            lambda job, limit: held.append(db.in_transaction()) or []
        )
        ci = mock.Mock(db=db)
        ci.kind_of.return_value = "jenkins"
        ci.runner_for.return_value = runner
        context = mock.Mock()
        context.config_of.return_value.targets = []

        pipelines = Pipelines(ci, context)
        pipelines.runs("o1", mock.Mock(ci_job="build"))

        self.assertEqual(held, [False])

    def test_the_request_connection_is_back_in_the_pool_before_the_config_store_opens_its_own(
        self,
    ):
        from sqlalchemy import create_engine, literal, select
        from sqlalchemy.orm import Session

        from app.services.ci.pipelines import Pipelines

        db = Session(create_engine("sqlite://"))
        held = []
        ci = mock.Mock(db=db)
        ci.kind_of.side_effect = (
            lambda org, app: db.execute(select(literal(1))) and "jenkins"
        )
        ci.runner_for.return_value.runs.return_value = []
        context = mock.Mock()
        context.config_of.side_effect = lambda app: held.append(
            db.in_transaction()
        ) or mock.Mock(targets=[])
        context.repo_of.side_effect = lambda app: held.append(db.in_transaction()) or ""

        Pipelines(ci, context).runs("o1", mock.Mock(ci_job="build"))

        self.assertTrue(held)
        self.assertNotIn(True, held)


class JobNamesTest(unittest.TestCase):
    def pipelines(self, kind="jenkins", ci_job=""):
        from action_platform.core.targets import TargetSpec
        from app.services.ci.pipelines import Pipelines

        ci = mock.Mock()
        ci.kind_of.return_value = kind
        context = mock.Mock()
        context.config_of.return_value.targets = [
            TargetSpec(
                name=f"{name}-prod",
                kind="jenkins",
                run_by="jenkins",
                stages=("prod",),
                options={"job": f"etl/{name}"},
            )
            for name in ("fiscal-daily", "cnpj-monthly")
        ]
        app = mock.Mock(ci_job=ci_job)

        return Pipelines(ci, context), app

    def test_a_ci_server_app_without_a_linked_job_lists_only_its_deploy_jobs(self):
        pipelines, app = self.pipelines()

        self.assertEqual(
            [j.name for j in pipelines.jobs("o1", app)],
            ["etl/fiscal-daily", "etl/cnpj-monthly"],
        )

    def test_a_job_is_found_by_the_last_part_of_its_path(self):
        pipelines, app = self.pipelines()

        self.assertEqual(
            pipelines.job_of("o1", app, "fiscal-daily").name, "etl/fiscal-daily"
        )
        self.assertEqual(
            pipelines.job_of("o1", app, "etl/cnpj-monthly").name, "etl/cnpj-monthly"
        )

    def test_an_empty_job_among_several_asks_for_one_by_name(self):
        from app.core.errors import Invalid, NotFound

        pipelines, app = self.pipelines()

        with self.assertRaises(Invalid) as caught:
            pipelines.job_of("o1", app, "")

        self.assertIn("etl/fiscal-daily", str(caught.exception))

        with self.assertRaises(NotFound) as caught:
            pipelines.job_of("o1", app, "nightly")

        self.assertIn("etl/cnpj-monthly", str(caught.exception))

    def test_the_log_of_a_short_job_name_reads_its_full_path(self):
        from action_platform.abc.ci_runner import LogChunk

        pipelines, app = self.pipelines()
        runner = pipelines.ci.runner_for.return_value
        runner.log.return_value = LogChunk(text="ok\n", next_start=3, more=False)

        chunk = pipelines.log("o1", app, "fiscal-daily", 106)

        self.assertEqual(chunk.text, "ok\n")
        self.assertEqual(runner.log.call_args.args[:2], ("etl/fiscal-daily", 106))

    def test_an_embedded_ci_keeps_its_whole_pipeline(self):
        pipelines, app = self.pipelines(kind="github_actions")

        self.assertEqual([j.name for j in pipelines.jobs("o1", app)], [""])
