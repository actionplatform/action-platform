"""The security scan of an app: lockfiles read from the host at the default branch and at what each scope runs, matched against OSV, kept with when each finding was seen and fixed."""

from __future__ import annotations

import json
import unittest
from datetime import datetime
from unittest import mock

from action_platform.core import rest
from app.services.jobs.kinds import Kind
from tests.test_access import GateCase

try:
    from fastapi.testclient import TestClient
except ImportError:
    TestClient = None

LOCK = {
    "lockfileVersion": 3,
    "packages": {
        "": {"dependencies": {"axios": "^1"}},
        "node_modules/axios": {
            "version": "1.6.8",
            "dependencies": {"follow-redirects": "^1"},
        },
        "node_modules/follow-redirects": {"version": "1.15.5"},
    },
}
AXIOS = {
    "id": "GHSA-wf5p-g6vw-rhxx",
    "aliases": ["CVE-2026-31201"],
    "summary": "SSRF through protocol-relative URLs",
    "modified": "2026-11-01T00:00:00Z",
    "database_specific": {"severity": "HIGH"},
    "affected": [
        {
            "package": {"ecosystem": "npm", "name": "axios"},
            "ranges": [
                {"type": "SEMVER", "events": [{"introduced": "0"}, {"fixed": "1.21.0"}]}
            ],
        }
    ],
}
REDIRECTS = {
    "id": "GHSA-cxjh-pqwp-8mfp",
    "modified": "2026-10-01T00:00:00Z",
    "severity": [
        {"type": "CVSS_V3", "score": "CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H"}
    ],
    "affected": [
        {
            "package": {"ecosystem": "npm", "name": "follow-redirects"},
            "ranges": [{"type": "SEMVER", "events": [{"introduced": "0"}]}],
        }
    ],
}


class Npm:
    def __init__(self) -> None:
        self.docs: dict[tuple[str, str], dict[str, str]] = {}
        self.asked: list[tuple[str, str]] = []

    def engines(self, name, version):
        self.asked.append((name, version))

        return self.docs.get((name, version), {})


class Host:
    def __init__(self) -> None:
        self.refs: dict[str, dict[str, str]] = {}
        self.calls: list[tuple[str, str]] = []
        self.limited = False

    def reader(self, credentials, repo):
        reader = mock.Mock()
        reader.file.side_effect = self.file
        reader.listing.side_effect = self.listing

        return reader

    def file(self, repo, ref, path):
        self.calls.append((ref, path))

        return self.refs.get(ref, {}).get(path)

    def listing(self, repo, ref, path):
        if self.limited:
            raise rest.RateLimited("spent", datetime(2030, 1, 1))

        return [p for p in self.refs.get(ref, {}) if p.rpartition("/")[0] == path]


class Osv:
    def __init__(self) -> None:
        self.records = {r["id"]: r for r in (AXIOS, REDIRECTS)}
        self.affects = {
            "axios": ["GHSA-wf5p-g6vw-rhxx"],
            "follow-redirects": ["GHSA-cxjh-pqwp-8mfp"],
        }
        self.fetched: list[str] = []

    def query(self, packages):
        from action_platform.core.vulnerabilities import Hit

        return [
            [Hit(i, self.records[i]["modified"]) for i in self.affects.get(p.name, [])]
            for p in packages
        ]

    def vuln(self, id):
        self.fetched.append(id)

        return self.records[id]


@unittest.skipUnless(TestClient, "fastapi is not installed")
class SecurityCase(GateCase):
    def setUp(self):
        super().setUp()
        from app.core.db.models import App, SourceHost
        from app.repositories.configuration.config_store import ConfigStore

        self.registry_id = self.register()

        with self.app.state.db.session() as s:
            s.add(
                SourceHost(
                    id="h1",
                    organization_id=self.org["id"],
                    kind="github",
                    name="github",
                    auth_kind="token",
                    token_encrypted=self.app.state.sealer.seal("ghp"),
                )
            )
            s.get(App, "a1").source_host_id = "h1"

        store = ConfigStore(self.app.state.db)
        store.set(
            self.registry_id,
            {
                **(store.get(self.registry_id) or {}),
                "source_host": {"kind": "github", "repo": "acme/demo"},
            },
        )
        self.host = Host()
        self.host.refs["main"] = {"package-lock.json": json.dumps(LOCK)}
        self.osv = Osv()
        self.npm_registry = Npm()

        for target, value in (
            ("app.services.security.scan.host_reader", self.host.reader),
            ("app.services.security.scan.OsvClient", lambda: self.osv),
            ("app.services.security.scan.NpmRegistry", lambda: self.npm_registry),
        ):
            patcher = mock.patch(target, side_effect=value)
            patcher.start()
            self.addCleanup(patcher.stop)

        refs = mock.patch(
            "app.services.security.scan.host_refs",
            return_value=mock.Mock(default_branch="main"),
        )
        refs.start()
        self.addCleanup(refs.stop)

    def deploy(self, stage: str, tag: str, at: datetime) -> None:
        from app.core.db.models import Deployment, Release

        with self.app.state.db.session() as s:
            s.add(
                Release(
                    id=f"r-{tag}",
                    app_id="a1",
                    tag=tag,
                    version=tag.lstrip("v"),
                    source="platform",
                )
            )
            s.add(
                Deployment(
                    id=f"d-{stage}-{tag}",
                    app_id="a1",
                    target="t",
                    kind="dokploy",
                    stage=stage,
                    version=tag.lstrip("v"),
                    release_id=f"r-{tag}",
                    status="success",
                    executor="platform",
                    external_ref=f"{stage}-{tag}",
                    started_at=at,
                    finished_at=at,
                )
            )

    def scan(self) -> dict:
        from app.repositories.workspace.source import get_registry
        from app.services.jobs.handlers import JobHandlers

        handlers = JobHandlers(self.app.state.db, self.app.state.sealer, get_registry())

        return handlers.security_scan(
            {"app_id": "a1", "organization_id": self.org["id"]}
        )

    def rows(self) -> list:
        from app.core.db.models import VulnerabilityFinding

        with self.app.state.db.session() as s:
            return sorted(
                (
                    (
                        r.ref_kind,
                        r.ref_name,
                        r.package,
                        r.vuln_id,
                        r.fixed_at is not None,
                        r,
                    )
                    for r in s.query(VulnerabilityFinding)
                ),
                key=lambda r: r[:4],
            )


class SecurityScanTest(SecurityCase):
    def test_main_and_each_deployed_scope(self):
        self.deploy("prod", "v1.0.0", datetime(2026, 11, 1))
        self.host.refs["v1.0.0"] = {
            "package-lock.json": json.dumps(LOCK),
            "package.json": "{}",
        }

        result = self.scan()

        self.assertIsNone(result["error"])
        self.assertEqual(result["findings"], 6)
        self.assertEqual(
            [r[:5] for r in self.rows()],
            [
                ("branch", "main", "axios", "CVE-2026-31201", False),
                ("branch", "main", "follow-redirects", "GHSA-cxjh-pqwp-8mfp", False),
                ("release", "latest", "axios", "CVE-2026-31201", False),
                ("release", "latest", "follow-redirects", "GHSA-cxjh-pqwp-8mfp", False),
                ("scope", "prod", "axios", "CVE-2026-31201", False),
                ("scope", "prod", "follow-redirects", "GHSA-cxjh-pqwp-8mfp", False),
            ],
        )
        axios = self.rows()[4][5]
        self.assertEqual((axios.ref, axios.version), ("v1.0.0", "1.0.0"))
        self.assertEqual(axios.severity, "high")
        self.assertEqual(axios.fix, "1.21.0")
        self.assertTrue(axios.direct)
        redirects = self.rows()[1][5]
        self.assertEqual(redirects.severity, "critical")
        self.assertEqual(redirects.score, 9.8)
        self.assertIsNone(redirects.fix)
        self.assertEqual(
            json.loads(redirects.dep_path), ["axios 1.6.8", "follow-redirects 1.15.5"]
        )
        self.assertEqual(
            sorted(self.osv.fetched), ["GHSA-cxjh-pqwp-8mfp", "GHSA-wf5p-g6vw-rhxx"]
        )

    def test_a_record_already_kept_is_not_fetched_again(self):
        self.scan()
        self.osv.fetched.clear()
        self.scan()

        self.assertEqual(self.osv.fetched, [])

    def test_a_fixed_dependency_closes_its_finding_and_a_return_reopens_it(self):
        self.scan()
        fixed = {
            **LOCK,
            "packages": {
                **LOCK["packages"],
                "node_modules/axios": {"version": "1.21.0"},
            },
        }
        self.host.refs["main"] = {"package-lock.json": json.dumps(fixed)}
        self.scan()

        state = {(r[2], r[4]) for r in self.rows()}
        self.assertIn(("axios", True), state)

        self.host.refs["main"] = {"package-lock.json": json.dumps(LOCK)}
        self.scan()

        self.assertIn(("axios", False), {(r[2], r[4]) for r in self.rows()})

    def test_no_lockfile_is_reported_and_keeps_the_findings(self):
        self.scan()
        self.host.refs["main"] = {"README.md": "x"}

        result = self.scan()

        self.assertEqual(result["error"], "no lockfile found")
        self.assertFalse(any(r[4] for r in self.rows()))

    def test_spent_quota_queues_the_scan_again_at_reset(self):
        from app.core.db.models import Job, SecurityScan

        self.host.limited = True
        result = self.scan()

        self.assertIn("quota", result["error"])

        with self.app.state.db.session() as s:
            again = s.query(Job).filter(Job.kind == Kind.SECURITY_SCAN).one()
            self.assertEqual(again.run_after, datetime(2030, 1, 1))
            self.assertEqual(again.priority, 0)
            self.assertIn("quota", s.get(SecurityScan, "a1").error)


class SecuritySweepTest(SecurityCase):
    def test_the_sweep_queues_every_app_at_the_lowest_priority(self):
        from app.core.db.models import Job
        from app.services.jobs import JobQueue
        from app.services.security import SecuritySweep

        queue = JobQueue(self.app.state.db)
        result = SecuritySweep(self.app.state.db, queue).run()

        self.assertEqual(result, {"apps": 1})

        with self.app.state.db.session() as s:
            jobs = {j.kind: (j.priority, j.app_id) for j in s.query(Job)}

        self.assertEqual(jobs[Kind.SECURITY_SCAN], (0, "a1"))
        self.assertEqual(jobs[Kind.SECURITY_SWEEP][0], 0)

    def test_the_scan_holds_the_security_lock_of_its_app(self):
        from app.services.jobs import handlers  # noqa: F401
        from app.services.jobs.registry import locks_of

        self.assertEqual(locks_of(Kind.SECURITY_SCAN), ("security",))
        self.assertEqual(locks_of(Kind.SECURITY_SWEEP), ())


class PushScanTest(SecurityCase):
    def setUp(self):
        super().setUp()
        from app.core.db.models import App
        from app.repositories.workspace.snapshots import SnapshotStore
        from app.repositories.workspace.source import get_registry
        from app.services.jobs import JobQueue
        from app.services.security import PushScan

        with self.app.state.db.session() as s:
            self.record = s.get(App, "a1")
            s.expunge(self.record)

        self.snapshots = SnapshotStore(self.app.state.db)
        self.queue = JobQueue(self.app.state.db)
        self.push = PushScan(get_registry(), self.queue)
        self.files = mock.Mock(return_value=["src/app.py"])
        self.reader = mock.Mock(spec=["changed_files"])
        self.reader.changed_files = self.files
        patcher = mock.patch(
            "app.services.security.push.host_reader", return_value=self.reader
        )
        patcher.start()
        self.addCleanup(patcher.stop)
        self.take("aaaaaaa")

    def take(self, sha: str, branch: str = "main") -> None:
        self.snapshots.set(
            self.record.registry_id,
            {"detail": {"branch": branch}, "commits": [{"sha": sha}]},
        )

    def after(self, before=("main", "aaaaaaa")):
        self.take("bbbbbbb")

        return self.push.after_sync(self.org["id"], self.record, before, None)

    def jobs(self) -> list:
        from app.core.db.models import Job

        with self.app.state.db.session() as s:
            return [(j.kind, j.priority) for j in s.query(Job)]

    def test_a_changed_lockfile_queues_a_scan_between_sweep_and_user(self):
        self.files.return_value = ["src/app.py", "web/package-lock.json"]

        self.assertIsNotNone(self.after())
        self.assertEqual(self.jobs(), [("security_scan", 1)])
        self.assertEqual(self.files.call_args.args[1:], ("aaaaaaa", "bbbbbbb"))

    def test_a_changed_manifest_queues_a_scan(self):
        self.files.return_value = ["pyproject.toml"]

        self.assertIsNotNone(self.after())

    def test_only_code_changed_queues_nothing(self):
        self.assertIsNone(self.after())
        self.assertEqual(self.jobs(), [])

    def test_a_head_that_did_not_move_queues_nothing(self):
        self.assertIsNone(
            self.push.after_sync(self.org["id"], self.record, ("main", "aaaaaaa"), None)
        )
        self.files.assert_not_called()
        self.assertEqual(self.jobs(), [])

    def test_a_scan_already_waiting_is_joined_and_raised(self):
        from app.services.jobs.queue import LOWEST
        from app.services.security import queue_scans

        waiting = queue_scans(
            self.queue, self.org["id"], [self.record], priority=LOWEST
        )
        self.files.return_value = ["uv.lock"]

        self.assertEqual(self.after(), waiting[0])
        self.assertEqual(self.jobs(), [("security_scan", 1)])

    def test_a_compare_failure_queues_the_scan_anyway(self):
        from action_platform.core.exception import ProviderError

        self.files.side_effect = ProviderError("compare failed")

        self.assertIsNotNone(self.after())
        self.assertEqual(self.jobs(), [("security_scan", 1)])

    def test_a_list_too_long_to_trust_queues_the_scan_anyway(self):
        self.files.return_value = None

        self.assertIsNotNone(self.after())

    def test_the_first_sync_queues_the_scan_anyway(self):
        self.assertIsNotNone(self.after(before=None))
        self.files.assert_not_called()

    def test_another_branch_queues_the_scan_anyway(self):
        self.assertIsNotNone(self.after(before=("develop", "aaaaaaa")))
        self.files.assert_not_called()

    def test_a_host_that_cannot_list_files_queues_the_scan_anyway(self):
        self.reader.changed_files = None
        del self.reader.changed_files

        self.assertIsNotNone(self.after())


if __name__ == "__main__":
    unittest.main()
