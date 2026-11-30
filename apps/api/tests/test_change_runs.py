"""Change runs: an overlay or any pending change committed through the code host — the issue, the `chore/<issue>-<slug>` branch from the git-flow base, the commit, the pull request — then in automatic mode the CI wait, the merge through MergeService and the optional release and deploy; a refusing gate stops the run with its reason and leaves the pull request open, and the manual merge takes over. The organization's default mode and the permissions each step needs."""

from __future__ import annotations

import json
import unittest
from datetime import timedelta
from pathlib import Path
from unittest import mock

from action_platform.core.context import (
    CommitRow,
    IssueRef,
    MergeRef,
    PRRef,
    PullRequestState,
)
from action_platform.core.scaffold.catalog import Cloud, Matrix
from app.services.jobs.kinds import Kind
from tests.support import seat_everywhere
from tests.test_access import GateCase

try:
    from fastapi.testclient import TestClient
except ImportError:
    TestClient = None

BASE = "/api/v1/projects/p1/apps/a1/change-runs"
TARGETS = "/api/v1/projects/p1/apps/a1/deploy-targets"


class CodeHost:
    """A code host answering through its API: files per commit, issues, commits, pull requests and merges recorded."""

    def __init__(self) -> None:
        self.trees: dict[str, dict[str, str]] = {"sha0": {"README.md": "demo\n"}}
        self.issues: list[tuple[str, str]] = []
        self.made: list[dict] = []
        self.prs: list[dict] = []
        self.merged: list[tuple] = []
        self.subjects: dict[str, list[str]] = {}
        self.state = PullRequestState(
            number=90,
            url="https://github.com/acme/demo/pull/90",
            head="chore/12-aws-lambda",
            base="main",
            sha="sha1",
            state="open",
            draft=False,
            checks="pending",
            reviews=None,
        )

    def detect(self, url: str) -> bool:
        return True

    def tree(self, repo, ref):
        return sorted(self.trees.get(ref, {}))

    def archive(self, repo, ref, dest: Path) -> None:
        for path, text in self.trees.get(ref, {}).items():
            (dest / path).parent.mkdir(parents=True, exist_ok=True)
            (dest / path).write_text(text, encoding="utf-8")

    def file(self, repo, ref, path):
        return self.trees.get(ref, {}).get(path)

    def listing(self, repo, ref, path):
        return []

    def commits(self, repo, ref, limit=50, path=None):
        return []

    def compare(self, repo, base, head):
        return [
            CommitRow(sha=f"c{n}", subject=s, author=None, date=None)
            for n, s in enumerate(self.subjects.get(head, []))
        ]

    def tags(self, repo):
        return []

    def commit_files(
        self, branch, parent, message, files, added=frozenset(), create=False
    ):
        sha = f"sha{len(self.trees)}"
        self.trees[sha] = {**self.trees[parent], **files}
        self.subjects.setdefault(branch, []).append(message)
        self.made.append(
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

    def tag_commit(self, tag, sha, message):
        return None

    def create_issue(self, repo, title, body, labels=None):
        self.issues.append((title, body))

        return IssueRef(number=12, url="https://github.com/acme/demo/issues/12")

    def open_pr(self, ctx, base, head, title, body, draft=False):
        self.prs.append(
            {"base": base, "head": head, "title": title, "body": body, "draft": draft}
        )

        return PRRef(number=90, url="https://github.com/acme/demo/pull/90")

    def pull_request(self, repo, number):
        return self.state

    def merge_pull_request(self, repo, number, method, sha):
        self.merged.append((number, method, sha))

        return MergeRef(number=number, sha="merge1")


@unittest.skipUnless(TestClient, "fastapi is not installed")
class ChangeRunCase(GateCase):
    def setUp(self):
        super().setUp()
        from app.core.db.models import App, SourceHost
        from app.repositories.configuration.config_store import ConfigStore

        self.registry_id = self.register()
        self.scopes("dev", "prod")
        self.configs = ConfigStore(self.app.state.db)
        self.project = {"name": "demo"}
        self.configure()

        with self.app.state.db.session() as s:
            s.add(
                SourceHost(
                    id="h1",
                    organization_id=self.org["id"],
                    kind="github",
                    name="GitHub",
                    auth_kind="token",
                    token_encrypted=self.app.state.sealer.seal("ghp"),
                )
            )
            s.get(App, "a1").source_host_id = "h1"

        self.overlays = Path(self.tmp_path) / "overlays"
        (self.overlays / "cloud" / "aws" / "lambda").mkdir(parents=True)
        (self.overlays / "cloud" / "aws" / "lambda" / "LAMBDA.md").write_text(
            "x\n", encoding="utf-8"
        )
        matrix = Matrix(clouds=[Cloud("aws/lambda", "AWS Lambda", root=self.overlays)])
        self.code = CodeHost()
        self.branches = {"main": "sha0"}

        for patcher in (
            mock.patch(
                "app.services.deploy_targets.service.TemplateRepos.resolve",
                return_value=(self.overlays, matrix),
            ),
            mock.patch(
                "app.services.configuration.service.TemplateRepos.resolve",
                return_value=(self.overlays, matrix),
            ),
            mock.patch(
                "app.services.configuration.change_flow.host_refs",
                side_effect=lambda url, creds: mock.Mock(
                    default_branch="main", branches=self.branches
                ),
            ),
            mock.patch(
                "app.services.activity.merge.build_source_host",
                side_effect=lambda *a, **k: self.code,
            ),
            mock.patch(
                "app.services.activity.merge.host_refs",
                side_effect=lambda url, creds: mock.Mock(
                    default_branch="main", branches=self.branches
                ),
            ),
        ):
            patcher.start()
            self.addCleanup(patcher.stop)

    def hold(self, action: str) -> None:
        from app.modules.governance.services.approvals import PolicyService

        with self.app.state.db.session() as s:
            PolicyService(s).save(
                self.org["id"],
                None,
                {"email_approvers": False, "no_self_approval": True},
                [{"action": action, "enabled": True, "roles": ["maintainer"]}],
                None,
            )

    def configure(self, **project) -> None:
        self.project = {"name": "demo", **project}
        self.configs.set(
            self.registry_id,
            {
                "project": self.project,
                "source_host": {"kind": "github", "repo": "acme/demo"},
                "deploy": {"targets": [{"name": "aws/lambda", "kind": "aws/lambda"}]},
            },
        )

    def role(self, role: str) -> None:
        with self.app.state.db.session() as s:
            seat_everywhere(s, role)

    def start(self, **body):
        return self.client.post(BASE, json=body, headers=self.h())

    def flow(self):
        from app.repositories.workspace.source import get_registry
        from app.services.configuration.change_flow import ChangeFlow
        from app.services.jobs import JobQueue

        return ChangeFlow(
            self.app.state.db,
            self.app.state.sealer,
            get_registry(),
            JobQueue(self.app.state.db),
            hosts=lambda credentials, repo: self.code,
        )

    def run_job(self, run_id: str, phase: str = "start") -> dict:
        return self.flow().run({"phase": phase, "run_id": run_id})

    def view(self, run_id: str) -> dict:
        res = self.client.get(f"{BASE}/{run_id}", headers=self.h())
        self.assertEqual(res.status_code, 200, res.text)

        return res.json()

    def started(self, **body) -> str:
        res = self.start(**body)
        self.assertEqual(res.status_code, 202, res.text)

        return res.json()["id"]

    def jobs(self, kind: str) -> list:
        from app.core.db.models import Job

        with self.app.state.db.session() as s:
            rows = s.query(Job).filter_by(kind=kind).all()

            for row in rows:
                s.expunge(row)

            return rows

    def finish(self, job_id: str, result: dict | None = None, error: str = "") -> None:
        from app.core.db.models import Job

        with self.app.state.db.session() as s:
            job = s.get(Job, job_id)
            job.status = "failed" if error else "done"
            job.result = json.dumps(result or {})
            job.error = error or None


class AutomaticTest(ChangeRunCase):
    def test_the_overlay_is_committed_on_a_chore_branch_and_waits_on_ci(self):
        run_id = self.started(mode="automatic", overlay="aws/lambda")
        queued = self.view(run_id)

        self.assertEqual(
            (queued["status"], queued["overlay"]), ("queued", "aws/lambda")
        )
        self.assertIn("LAMBDA.md", queued["files"])
        self.assertIn("platform.toml", queued["files"])

        result = self.run_job(run_id)

        self.assertEqual(result["status"], "waiting_ci", result)
        commit = self.code.made[0]
        self.assertEqual(
            (commit["branch"], commit["parent"], commit["create"]),
            ("chore/12-aws-lambda", "sha0", True),
        )
        self.assertEqual(
            commit["message"],
            "chore(deploy): apply the aws/lambda deploy overlay (#12)",
        )
        self.assertIn("LAMBDA.md", commit["added"])
        self.assertEqual(
            (self.code.prs[0]["base"], self.code.prs[0]["draft"]), ("main", False)
        )
        self.assertIn("Closes #12", self.code.prs[0]["body"])
        run = self.view(run_id)
        self.assertEqual(run["status"], "waiting_ci")
        self.assertEqual(run["pull_request"]["number"], 90)
        self.assertEqual(
            [e["step"] for e in run["events"]],
            ["issue", "branch", "commit", "pull_request", "ci"],
        )
        changes = self.client.get(
            "/api/v1/projects/p1/apps/a1/changes", headers=self.h()
        ).json()
        self.assertEqual(changes["files"], [])

    def test_a_repository_with_develop_takes_the_branch_from_develop(self):
        self.branches = {"main": "sha0", "develop": "sha0"}
        run_id = self.started(mode="automatic", overlay="aws/lambda")
        self.run_job(run_id)

        self.assertEqual(self.code.prs[0]["base"], "develop")
        self.assertEqual(self.view(run_id)["base"], "develop")

    def test_green_ci_merges_through_the_merge_gates(self):
        run_id = self.started(mode="automatic", overlay="aws/lambda")
        self.run_job(run_id)
        self.code.state.checks = "success"

        result = self.run_job(run_id, "check")

        self.assertEqual(result["status"], "done", result)
        self.assertEqual(self.code.merged, [(90, "squash", "sha1")])
        run = self.view(run_id)
        self.assertEqual((run["status"], run["merge_sha"]), ("done", "merge1"))
        self.assertEqual(run["events"][-2]["step"], "merged")

    def test_pending_ci_waits_without_holding_a_worker(self):
        from app.services.configuration.change_runs import ChangeRunWatch
        from app.services.jobs import JobQueue

        run_id = self.started(mode="automatic", overlay="aws/lambda")
        self.run_job(run_id)

        self.assertEqual(self.run_job(run_id, "check")["status"], "waiting_ci")
        self.assertEqual(self.code.merged, [])
        self.assertEqual(
            ChangeRunWatch(self.app.state.db, JobQueue(self.app.state.db)).delivered(
                ["a1"]
            ),
            1,
        )
        checks = [j for j in self.jobs(Kind.CHANGE_RUN) if '"check"' in j.payload]
        self.assertEqual(len(checks), 1)

    def test_a_required_review_stops_the_run_and_leaves_the_pull_request_open(self):
        run_id = self.started(mode="automatic", overlay="aws/lambda")
        self.run_job(run_id)
        self.code.state.checks = "success"
        self.code.state.reviews = "required"

        result = self.run_job(run_id, "check")

        self.assertEqual(result["status"], "blocked", result)
        self.assertEqual(self.code.merged, [])
        run = self.view(run_id)
        self.assertEqual(run["status"], "blocked")
        self.assertIn("the reviews the base branch requires are missing", run["reason"])
        self.assertTrue(run["mergeable"])
        self.assertEqual(run["pull_request"]["number"], 90)

    def test_red_ci_stops_the_run(self):
        run_id = self.started(mode="automatic", overlay="aws/lambda")
        self.run_job(run_id)
        self.code.state.checks = "failure"

        result = self.run_job(run_id, "check")

        self.assertEqual(result["status"], "blocked")
        self.assertEqual(self.code.merged, [])
        run = self.view(run_id)
        self.assertEqual(run["reason"], "CI failed on sha1: #90 stays open")
        self.assertEqual(run["events"][-1]["step"], "ci_failed")

    def test_an_app_without_ci_merges_with_no_check_reported(self):
        self.configure(ci="none")
        self.code.state.checks = None
        run_id = self.started(mode="automatic", overlay="aws/lambda")

        result = self.run_job(run_id)

        self.assertEqual(result["status"], "done", result)
        self.assertEqual(len(self.code.merged), 1)

    def test_no_check_reported_in_time_stops_an_app_with_ci(self):
        from app.core.db.models import ChangeRun
        from app.core.shared.clock import now

        run_id = self.started(mode="automatic", overlay="aws/lambda")
        self.run_job(run_id)
        self.code.state.checks = None

        self.assertEqual(self.run_job(run_id, "check")["status"], "waiting_ci")

        with self.app.state.db.session() as s:
            s.get(ChangeRun, run_id).waiting_since = now() - timedelta(minutes=16)

        self.assertEqual(self.run_job(run_id, "check")["status"], "blocked")
        self.assertIn("no CI check reported", self.view(run_id)["reason"])

    def test_release_and_deploy_follow_the_merge(self):
        from app.core.db.models import Release, ReleaseReadiness

        self.code.state.checks = "success"
        run_id = self.started(
            mode="automatic", overlay="aws/lambda", release=True, scope="dev"
        )
        self.run_job(run_id)

        self.assertEqual(self.run_job(run_id, "check")["status"], "releasing")
        release = self.jobs(Kind.RELEASE)[0]
        self.assertEqual(
            json.loads(release.payload)["body"],
            {"level": "patch", "dry_run": False, "branch": "main", "latest": True},
        )
        self.assertEqual(self.run_job(run_id, "check")["status"], "releasing")

        self.finish(release.id, {"next": "1.0.1"})

        with self.app.state.db.session() as s:
            s.add(Release(id="r1", app_id="a1", tag="v1.0.1", source="platform"))
            s.flush()
            s.add(
                ReleaseReadiness(
                    id="rr1", release_id="r1", stage="dev", status="queued"
                )
            )

        self.assertEqual(self.run_job(run_id, "check")["status"], "releasing")
        self.assertEqual(self.view(run_id)["release_tag"], "v1.0.1")

        with self.app.state.db.session() as s:
            row = s.get(ReleaseReadiness, "rr1")
            row.status, row.ok = "done", True

        self.assertEqual(self.run_job(run_id, "check")["status"], "deploying")
        deploy = self.jobs(Kind.DEPLOY)[0]
        self.assertEqual(
            json.loads(deploy.payload)["body"],
            {"stage": "dev", "dry_run": False, "version": "v1.0.1"},
        )

        self.finish(deploy.id, [{"ok": True}])

        self.assertEqual(self.run_job(run_id, "check")["status"], "done")
        run = self.view(run_id)
        self.assertEqual(run["reason"], "v1.0.1 deployed to dev")
        self.assertEqual(
            [e["step"] for e in run["events"]],
            [
                "issue",
                "branch",
                "commit",
                "pull_request",
                "ci",
                "ci_passed",
                "merged",
                "release",
                "released",
                "deploy",
                "deployed",
            ],
        )

    def test_failed_readiness_stops_before_the_deploy(self):
        from app.core.db.models import Release, ReleaseReadiness

        self.code.state.checks = "success"
        run_id = self.started(
            mode="automatic", overlay="aws/lambda", release=True, scope="dev"
        )
        self.run_job(run_id)
        self.run_job(run_id, "check")
        self.finish(self.jobs(Kind.RELEASE)[0].id, {"next": "1.0.1"})

        with self.app.state.db.session() as s:
            s.add(Release(id="r1", app_id="a1", tag="v1.0.1", source="platform"))
            s.flush()
            s.add(
                ReleaseReadiness(
                    id="rr1",
                    release_id="r1",
                    stage="dev",
                    status="done",
                    ok=False,
                    checks=json.dumps(
                        [
                            {
                                "name": "image",
                                "ok": False,
                                "detail": "no image for v1.0.1",
                            }
                        ]
                    ),
                )
            )

        self.assertEqual(self.run_job(run_id, "check")["status"], "blocked")
        self.assertEqual(
            self.view(run_id)["reason"],
            "v1.0.1 is not ready for dev: no image for v1.0.1",
        )
        self.assertEqual(self.jobs(Kind.DEPLOY), [])

    def test_a_failed_release_fails_the_run(self):
        self.code.state.checks = "success"
        run_id = self.started(mode="automatic", overlay="aws/lambda", release=True)
        self.run_job(run_id)
        self.run_job(run_id, "check")
        self.finish(self.jobs(Kind.RELEASE)[0].id, error="no tag")

        self.assertEqual(self.run_job(run_id, "check")["status"], "failed")
        self.assertEqual(self.view(run_id)["reason"], "the release failed: no tag")

    def test_a_merge_the_policy_holds_waits_for_its_request_and_stops_the_run(self):
        self.hold("merge")
        self.code.state.checks = "success"
        run_id = self.started(
            mode="automatic", overlay="aws/lambda", release=True, scope="dev"
        )
        self.run_job(run_id)

        self.assertEqual(self.run_job(run_id, "check")["status"], "blocked")
        self.assertEqual(self.code.merged, [])
        [merge] = self.jobs(Kind.MERGE)
        self.assertEqual(
            json.loads(merge.payload)["body"], {"number": 90, "dry_run": False}
        )
        self.assertEqual(self.jobs(Kind.RELEASE), [])
        run = self.view(run_id)
        self.assertIn("waits for an approval", run["reason"])
        self.assertEqual(run["events"][-1]["step"], "merge_held")

    def test_a_release_the_policy_holds_stops_the_run_before_the_deploy(self):
        self.code.state.checks = "success"
        run_id = self.started(
            mode="automatic", overlay="aws/lambda", release=True, scope="dev"
        )
        self.run_job(run_id)
        self.run_job(run_id, "check")

        self.finish(
            self.jobs(Kind.RELEASE)[0].id,
            {"next": "1.0.1", "approval": "r9", "message": "waiting for approval: r9"},
        )

        self.assertEqual(self.run_job(run_id, "check")["status"], "blocked")
        self.assertIn("r9", self.view(run_id)["reason"])
        self.assertEqual(self.jobs(Kind.DEPLOY), [])

    def test_a_second_start_answers_the_run_that_has_not_ended(self):
        first = self.started(mode="automatic", overlay="aws/lambda")

        self.assertEqual(self.started(mode="automatic", overlay="aws/lambda"), first)


class ManualTest(ChangeRunCase):
    def test_manual_opens_the_pull_request_and_stops(self):
        run_id = self.started(mode="manual", overlay="aws/lambda")

        result = self.run_job(run_id)

        self.assertEqual(result["status"], "open", result)
        run = self.view(run_id)
        self.assertTrue(run["mergeable"])
        self.assertEqual(
            run["reason"], "#90 is open: merge it once its merge plan is ok"
        )
        self.assertEqual(self.code.merged, [])

    def test_the_merge_plan_names_its_problems_then_the_merge_ends_the_run(self):
        run_id = self.started(mode="manual", overlay="aws/lambda")
        self.run_job(run_id)
        url = f"{BASE}/{run_id}/merge"

        plan = self.client.post(url, json={"dry_run": True}, headers=self.h()).json()
        self.assertFalse(plan["plan"]["ok"])
        self.assertIn("CI is still running on sha1", plan["plan"]["problems"])

        refused = self.client.post(url, json={"dry_run": False}, headers=self.h())
        self.assertEqual(refused.status_code, 409, refused.text)

        self.code.state.checks = "success"
        merged = self.client.post(url, json={"dry_run": False}, headers=self.h())

        self.assertEqual(merged.status_code, 200, merged.text)
        self.assertTrue(merged.json()["plan"]["merged"])
        self.assertEqual(merged.json()["run"]["status"], "done")
        self.assertEqual(len(self.code.merged), 1)

    def test_a_blocked_automatic_run_merges_by_hand(self):
        run_id = self.started(mode="automatic", overlay="aws/lambda")
        self.run_job(run_id)
        self.code.state.checks = "success"
        self.code.state.reviews = "required"
        self.run_job(run_id, "check")
        self.code.state.reviews = "approved"

        res = self.client.post(
            f"{BASE}/{run_id}/merge", json={"dry_run": False}, headers=self.h()
        )

        self.assertEqual(res.status_code, 200, res.text)
        self.assertEqual(res.json()["run"]["status"], "done")

    def test_a_merge_by_hand_into_main_the_policy_holds_is_refused(self):
        self.hold("merge")
        run_id = self.started(mode="manual", overlay="aws/lambda")
        self.run_job(run_id)
        self.code.state.checks = "success"
        url = f"{BASE}/{run_id}/merge"

        self.assertEqual(
            self.client.post(url, json={"dry_run": True}, headers=self.h()).status_code,
            200,
        )
        refused = self.client.post(url, json={"dry_run": False}, headers=self.h())

        self.assertEqual(refused.status_code, 409, refused.text)
        self.assertIn("approval policy holds merges", refused.text)
        self.assertEqual(self.code.merged, [])

    def test_any_pending_change_runs_without_an_overlay(self):
        from app.repositories.workspace.source import get_registry

        get_registry().drafts.replace(self.registry_id, {"notes.md": "hello\n"})
        run_id = self.started(mode="manual")
        self.run_job(run_id)

        commit = self.code.made[0]
        self.assertEqual(commit["branch"], "chore/12-platform-changes")
        self.assertEqual(
            commit["message"],
            "chore(platform): commit the platform's pending changes (#12)",
        )
        self.assertIn("notes.md", commit["files"])

    def test_nothing_pending_is_refused(self):
        with mock.patch(
            "app.services.configuration.change_runs.ConfigurationService.manifest",
            return_value={"mirrored": True},
        ):
            res = self.start(mode="manual")

        self.assertEqual(res.status_code, 409, res.text)
        self.assertIn("no pending change", res.text)

    def test_a_pending_deletion_is_refused(self):
        from app.repositories.workspace.source import get_registry

        get_registry().drafts.replace(self.registry_id, {"old.md": None})

        with mock.patch(
            "app.services.configuration.change_runs.ConfigurationService.manifest",
            return_value={"mirrored": True},
        ):
            res = self.start(mode="manual")

        self.assertEqual(res.status_code, 400, res.text)
        self.assertIn("delete old.md", res.text)

    def test_a_release_needs_the_automatic_flow(self):
        res = self.start(mode="manual", overlay="aws/lambda", release=True)

        self.assertEqual(res.status_code, 400, res.text)

    def test_a_deploy_needs_a_release_and_a_known_scope(self):
        self.assertEqual(
            self.start(mode="automatic", overlay="aws/lambda", scope="dev").status_code,
            400,
        )
        self.assertEqual(
            self.start(
                mode="automatic", overlay="aws/lambda", release=True, scope="qa"
            ).status_code,
            400,
        )


class PermissionsTest(ChangeRunCase):
    def test_a_viewer_cannot_start_a_run(self):
        self.role("viewer")

        self.assertEqual(
            self.start(mode="manual", overlay="aws/lambda").status_code, 403
        )
        self.assertEqual(self.client.get(BASE, headers=self.h()).status_code, 200)

    def test_a_developer_runs_manual_but_neither_automatic_nor_merge(self):
        run_id = self.started(mode="manual", overlay="aws/lambda")
        self.run_job(run_id)
        self.role("developer")

        self.assertEqual(
            self.start(mode="automatic", overlay="aws/lambda").status_code, 403
        )
        self.assertEqual(
            self.client.post(
                f"{BASE}/{run_id}/merge", json={"dry_run": False}, headers=self.h()
            ).status_code,
            403,
        )

    def test_a_developer_starts_a_manual_run_on_a_target_off_production(self):
        self.configs.set(
            self.registry_id,
            {
                "project": self.project,
                "source_host": {"kind": "github", "repo": "acme/demo"},
                "deploy": {
                    "targets": [
                        {"name": "aws/lambda", "kind": "aws/lambda", "stages": ["dev"]}
                    ]
                },
            },
        )
        self.role("developer")

        self.assertEqual(
            self.start(mode="manual", overlay="aws/lambda").status_code, 202
        )

    def test_a_developer_cannot_apply_the_overlay_of_a_production_target(self):
        self.role("developer")
        res = self.start(mode="manual", overlay="aws/lambda")

        self.assertEqual(res.status_code, 403, res.text)
        self.assertIn("prod", res.json()["detail"])
        self.role("deployer")
        self.assertEqual(
            self.start(mode="manual", overlay="aws/lambda").status_code, 202
        )


class SettingTest(ChangeRunCase):
    def test_manual_is_the_default_and_a_start_takes_it(self):
        self.assertEqual(
            self.client.get("/api/v1/settings/change-flow", headers=self.h()).json(),
            {"mode": "manual"},
        )
        run_id = self.started(overlay="aws/lambda")

        self.assertEqual(self.view(run_id)["mode"], "manual")
        listed = self.client.get(BASE, headers=self.h()).json()
        self.assertEqual(listed["default_mode"], "manual")
        self.assertEqual([r["id"] for r in listed["items"]], [run_id])

    def test_an_admin_sets_automatic(self):
        res = self.client.put(
            "/api/v1/settings/change-flow", json={"mode": "automatic"}, headers=self.h()
        )

        self.assertEqual(res.status_code, 200, res.text)
        self.assertEqual(
            self.view(self.started(overlay="aws/lambda"))["mode"], "automatic"
        )

    def test_a_developer_cannot_change_the_default(self):
        self.role("developer")

        res = self.client.put(
            "/api/v1/settings/change-flow", json={"mode": "automatic"}, headers=self.h()
        )

        self.assertEqual(res.status_code, 403)
