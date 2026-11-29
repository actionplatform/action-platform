"""The platform's fix pull request: queued once per app, an open one answered instead of a second, and the job that bumps, relocks, pushes a git-flow branch from a temporary clone and opens the pull request."""

from __future__ import annotations

import json
import subprocess
import unittest
from datetime import datetime
from pathlib import Path
from unittest import mock

from action_platform.core.context import PRRef
from action_platform.testing.fixtures import git
from app.services.jobs.kinds import Kind
from tests.support import seat_everywhere
from tests.test_security_scan import LOCK, SecurityCase

BASE = "/api/v1/projects/p1/security"
FIXED = {
    **LOCK,
    "packages": {
        **LOCK["packages"],
        "node_modules/axios": {
            "version": "1.21.0",
            "dependencies": {"follow-redirects": "^1"},
        },
    },
}


class Offline:
    def dependencies(self, name):
        return None


class Host:
    name = "github"

    def __init__(self) -> None:
        self.opened: list[dict] = []

    def open_pr(self, ctx, base, head, title, body, draft=False):
        self.opened.append({"base": base, "head": head, "title": title, "body": body})

        return PRRef(number=88, url="https://github.com/acme/demo/pull/88")


class FixCase(SecurityCase):
    def setUp(self):
        super().setUp()
        (self.repo / "package.json").write_text(
            json.dumps({"name": "demo", "dependencies": {"axios": "^1.6.8"}}, indent=2)
            + "\n",
            encoding="utf-8",
        )
        (self.repo / "package-lock.json").write_text(
            json.dumps(LOCK, indent=2) + "\n", encoding="utf-8"
        )
        git(self.repo, "add", "package.json", "package-lock.json")
        git(self.repo, "commit", "-q", "-m", "chore: lockfile")
        self.code_host = Host()
        self.runs: list[tuple[list[str], Path]] = []
        self.branches = {"main": "x"}

        for target, value in (
            (
                "app.services.security.fix.ActivityService.source_for",
                mock.Mock(return_value=self.code_host),
            ),
            (
                "app.services.security.fix.host_refs",
                mock.Mock(
                    side_effect=lambda url, creds: mock.Mock(
                        default_branch="main", branches=self.branches
                    )
                ),
            ),
        ):
            patcher = mock.patch(target, value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def role(self, role: str) -> None:
        with self.app.state.db.session() as s:
            seat_everywhere(s, role)

    def npm(self, args, cwd):
        self.runs.append((args, cwd))
        (cwd / "package-lock.json").write_text(
            json.dumps(FIXED, indent=2) + "\n", encoding="utf-8"
        )

        return subprocess.CompletedProcess(args, 0, "", "")

    def fix(self) -> dict:
        from app.repositories.workspace.source import get_registry
        from app.services.security import SecurityFix

        return SecurityFix(
            self.app.state.db,
            self.app.state.sealer,
            get_registry(),
            run=self.npm,
            releases=Offline(),
        ).run("a1")

    def platform_pr(self, number: int = 41, state: str = "open") -> None:
        from app.core.db.models import PullRequest

        with self.app.state.db.session() as s:
            s.add(
                PullRequest(
                    id=f"pr{number}",
                    app_id="a1",
                    number=number,
                    title="fix(security): bump axios to 1.21.0",
                    url=f"https://github.com/acme/demo/pull/{number}",
                    author="platform-bot",
                    head="bugfix/20261127-security-axios",
                    base="main",
                    state=state,
                    created_at=datetime(2026, 11, 27),
                    updated_at=datetime(2026, 11, 27),
                    source="github",
                )
            )


class FixEndpointTest(FixCase):
    def test_queues_one_live_job_per_app(self):
        from app.core.db.models import Job

        res = self.client.post(
            f"{BASE}/fix-pr", json={"app_id": "a1"}, headers=self.h()
        )
        again = self.client.post(
            f"{BASE}/fix-pr", json={"app_id": "a1"}, headers=self.h()
        )

        self.assertEqual(res.status_code, 202, res.text)
        self.assertIsNotNone(res.json()["job_id"])
        self.assertIsNone(res.json()["pull_request"])
        self.assertEqual(again.json()["job_id"], res.json()["job_id"])

        with self.app.state.db.session() as s:
            job = s.query(Job).filter(Job.kind == Kind.SECURITY_FIX).one()
            self.assertEqual((job.app_id, job.priority), ("a1", 2))

    def test_an_open_fix_pull_request_is_answered_instead_of_a_job(self):
        from app.core.db.models import Job

        self.platform_pr(41, "closed")
        self.platform_pr(42)

        body = self.client.post(
            f"{BASE}/fix-pr", json={"app_id": "a1"}, headers=self.h()
        ).json()

        self.assertEqual(
            body,
            {
                "job_id": None,
                "pull_request": {
                    "number": 42,
                    "url": "https://github.com/acme/demo/pull/42",
                },
            },
        )

        with self.app.state.db.session() as s:
            self.assertEqual(
                s.query(Job).filter(Job.kind == Kind.SECURITY_FIX).count(), 0
            )

    def test_viewers_may_not_and_another_app_is_not_found(self):
        self.assertEqual(
            self.client.post(
                f"{BASE}/fix-pr", json={"app_id": "nope"}, headers=self.h()
            ).status_code,
            404,
        )
        self.role("viewer")
        self.assertEqual(
            self.client.post(
                f"{BASE}/fix-pr", json={"app_id": "a1"}, headers=self.h()
            ).status_code,
            403,
        )

    def test_the_platform_fix_pull_request_shows_on_the_vulnerability(self):
        self.scan()
        self.platform_pr(42)

        items = self.client.get(BASE, headers=self.h()).json()["items"]
        by_id = {i["id"]: i for i in items}

        self.assertEqual(
            by_id["CVE-2026-31201"]["apps"][0]["fix_pr"],
            {"number": 42, "url": "https://github.com/acme/demo/pull/42"},
        )
        self.assertIsNone(by_id["GHSA-cxjh-pqwp-8mfp"]["apps"][0]["fix_pr"])


class FixJobTest(FixCase):
    def test_bumps_relocks_pushes_and_opens_the_pull_request(self):
        from app.core.db.models import PullRequest

        self.scan()
        result = self.fix()
        head = result["branch"]

        self.assertRegex(head, r"^bugfix/\d{8}-security-axios$")
        self.assertEqual(result["base"], "main")
        self.assertEqual(
            result["pull_request"],
            {"number": 88, "url": "https://github.com/acme/demo/pull/88"},
        )
        self.assertEqual(
            result["fixed"],
            [{"package": "axios", "lockfile": "package-lock.json", "to": "1.21.0"}],
        )
        self.assertEqual(self.runs[0][0][:3], ["npm", "install", "--package-lock-only"])
        self.assertFalse(self.runs[0][1].exists())
        opened = self.code_host.opened[0]
        self.assertEqual(
            (opened["base"], opened["head"], opened["title"]),
            ("main", head, "fix(security): bump axios to 1.21.0"),
        )
        self.assertIn(
            "| `axios` | 1.6.8 | 1.21.0 | `package-lock.json` | CVE-2026-31201 |",
            opened["body"],
        )
        self.assertEqual(
            git(self.repo, "log", "-1", "--format=%s", head),
            "fix(security): bump axios to 1.21.0",
        )
        self.assertEqual(
            sorted(git(self.repo, "diff", "--name-only", "main", head).splitlines()),
            ["package-lock.json", "package.json"],
        )
        manifest = json.loads(git(self.repo, "show", f"{head}:package.json"))
        self.assertEqual(manifest["dependencies"]["axios"], "^1.21.0")

        with self.app.state.db.session() as s:
            row = s.query(PullRequest).filter(PullRequest.number == 88).one()
            self.assertEqual((row.head, row.state), (head, "open"))

        again = self.fix()

        self.assertEqual(
            again, {"pull_request": result["pull_request"], "existing": True}
        )
        self.assertEqual(len(self.code_host.opened), 1)

    def test_a_failed_install_answers_the_package_manager_error(self):
        def failing(args, cwd):
            self.runs.append((args, cwd))

            return subprocess.CompletedProcess(
                args,
                1,
                "",
                "npm error Cannot read properties of null (reading 'edgesOut')\n"
                f"npm error path {cwd}/node_modules/vitest\n"
                "npm error A complete log of this run can be found in: /home/app/.npm/_logs/x-debug-0.log\n",
            )

        self.npm = failing
        self.scan()

        result = self.fix()
        reasons = {x["reason"] for x in result["left"]}

        self.assertEqual(result["skipped"], "no file changed")
        self.assertEqual(
            reasons,
            {
                "npm install failed: npm error Cannot read properties of null (reading 'edgesOut'); npm error path node_modules/vitest"
            },
        )

    def test_branches_from_develop_when_the_repository_has_it(self):
        git(self.repo, "branch", "develop", "main")
        self.branches["develop"] = "y"
        self.scan()

        result = self.fix()

        self.assertEqual(result["base"], "develop")
        self.assertEqual(self.code_host.opened[0]["base"], "develop")

    def test_accepted_risks_and_findings_without_a_fix_move_nothing(self):
        self.scan()
        self.role("admin")
        self.client.post(
            f"{BASE}/risks",
            json={
                "vuln_id": "CVE-2026-31201",
                "reason": "internal",
                "until": "2099-12-31",
            },
            headers=self.h(),
        )

        result = self.fix()

        self.assertIn("skipped", result)
        self.assertEqual(self.runs, [])
        self.assertEqual(self.code_host.opened, [])

    def test_runs_as_a_job_kind_holding_the_security_lock(self):
        from app.services.jobs import handlers  # noqa: F401
        from app.services.jobs.registry import kinds, locks_of

        self.assertIn("security_fix", kinds())
        self.assertEqual(locks_of(Kind.SECURITY_FIX), ("security",))


class FixTitleTest(unittest.TestCase):
    def test_one_package_in_two_major_lines_names_both_targets(self):
        from action_platform.core.vulnerabilities.remedy import Bump
        from app.services.security.fix import title_of

        found = [
            Bump(
                "package-lock.json",
                "npm",
                "brace-expansion",
                ("2.0.1",),
                "2.0.2",
                False,
                (),
            ),
            Bump(
                "package-lock.json",
                "npm",
                "brace-expansion",
                ("1.1.11",),
                "1.1.12",
                False,
                (),
            ),
        ]

        self.assertEqual(
            title_of(found), "fix(security): bump brace-expansion to 1.1.12 and 2.0.2"
        )
