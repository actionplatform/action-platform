"""Migrate name moves a scope's AWS resources from `ap-<org>-<project>-<app>` to the app's own prefix: the new ones deployed and checked first, the old ones deleted only after, and never when they hold data."""

from __future__ import annotations

import json
import unittest
from base64 import urlsafe_b64decode
from datetime import datetime

from action_platform.core.context import Context, DeployResult, Diagnosis
from action_platform.core.exception import DeployError
from action_platform.core.naming import aws_app_prefix
from action_platform.testing.operations import MockTarget
from tests.test_access import GateCase

try:
    from fastapi.testclient import TestClient
except ImportError:
    TestClient = None

BASE = "/api/v1/projects/p1/apps/a1"
MIGRATE = f"{BASE}/deploy-targets/api/migrate-name"
OLD = "ap-acme-web-demo"
NEW = aws_app_prefix("acme", "demo")
STATELESS = "AWS::ApiGatewayV2::Api,AWS::IAM::Role,AWS::Lambda::Function"
TAGS = "https://aws.amazon.com/tags"


def prefix_of(ctx: Context) -> str:
    token = ctx.identity_token("sts.amazonaws.com") or ""
    claims = json.loads(urlsafe_b64decode(token.split(".")[1] + "=="))

    return claims[TAGS]["principal_tags"]["action-platform:prefix"][0]


class Account:
    def __init__(self) -> None:
        self.stacks: dict[str, dict[str, str]] = {}
        self.healthy = True
        self.reports_domains = True
        self.reports_resources = True
        self.delete_fails = False


class FakeLambda(MockTarget):
    name = "aws/lambda"
    account = Account()

    def stack(self, ctx: Context) -> str:
        return f"{prefix_of(ctx)}-{ctx.stage}"

    def deploy(self, ctx: Context) -> DeployResult:
        stack = self.stack(ctx)
        self.account.stacks[stack] = stack_of(ctx.next_version)

        if not self.account.healthy:
            return DeployResult(
                ok=False,
                target=self.name,
                version=ctx.next_version,
                error="GET /health answered 502",
            )

        return DeployResult(
            ok=True,
            target=self.name,
            version=ctx.next_version,
            url=f"https://{stack}.example",
        )

    def diagnose(self, ctx: Context) -> Diagnosis:
        stack = self.stack(ctx)
        found = self.account.stacks.get(stack)

        if found is None:
            return Diagnosis(
                ok=False, target=self.name, status="missing", details={"stack": stack}
            )

        details = {"stack": stack}

        if self.account.reports_domains:
            details["domains"] = found["domains"]

        if self.account.reports_resources:
            details["resources"] = found["resources"]

        return Diagnosis(
            ok=True,
            target=self.name,
            status="UPDATE_COMPLETE",
            url=f"https://{stack}.example",
            details=details,
        )

    def delete(self, ctx: Context) -> None:
        if self.account.delete_fails:
            raise DeployError(f"{self.stack(ctx)} is DELETE_FAILED")

        self.account.stacks.pop(self.stack(ctx), None)


def stack_of(version: str) -> dict[str, str]:
    return {"version": version, "domains": "", "resources": STATELESS}


@unittest.skipUnless(TestClient, "fastapi is not installed")
class MigrateNameTest(GateCase):
    def setUp(self):
        super().setUp()
        self.setenv("AP_PUBLIC_URL", "https://ap.example.com")
        from app.core.db.models import AwsLegacyPrefix, Deployment
        from app.repositories.configuration.config_store import ConfigStore

        self.registry_id = self.register()
        self.scopes("dev", "prod")
        ConfigStore(self.app.state.db).set(
            self.registry_id,
            {
                "project": {"name": "demo"},
                "deploy": {"targets": [{"name": "api", "kind": "aws/lambda"}]},
            },
        )
        self.account = FakeLambda.account = Account()
        self.account.stacks[f"{OLD}-prod"] = stack_of("1.2.3")
        self.patch(
            "action_platform.core.module.load_deploy_targets",
            value=lambda: {"aws/lambda": FakeLambda},
        )

        with self.app.state.db.session() as s:
            s.add(AwsLegacyPrefix(app_id="a1", stage="prod", prefix=OLD))
            s.add(
                Deployment(
                    id="shipped",
                    app_id="a1",
                    target="api",
                    kind="aws/lambda",
                    executor="platform",
                    external_ref="job-1",
                    stage="prod",
                    version="1.2.3",
                    status="success",
                    url=f"https://{OLD}-prod.example",
                    started_at=datetime(2026, 11, 1, 9, 0),
                    finished_at=datetime(2026, 11, 1, 9, 5),
                )
            )

    def migrate(self, scope: str = "prod", **body):
        return self.client.post(
            MIGRATE, json={"scope": scope, **body}, headers=self.h()
        )

    def work(self) -> None:
        from app.services.jobs.worker import Worker

        Worker(self.app.state.db, self.app.state.secrets, "test").run(once=True)

    def job(self, id: str) -> dict:
        return self.client.get(f"/api/v1/jobs/{id}", headers=self.h()).json()

    def legacy(self) -> dict[str, str]:
        from app.repositories.deployments import AwsLegacyPrefixes

        with self.app.state.db.session() as s:
            return AwsLegacyPrefixes(s).of_app("a1")

    def newest(self) -> dict:
        rows = self.client.get(f"{BASE}/deployments", headers=self.h()).json()

        return rows["deployments"][0]

    def jobs(self) -> list[dict]:
        listed = self.client.get(
            "/api/v1/jobs", params={"app": self.registry_id}, headers=self.h()
        ).json()["items"]

        return [j for j in listed if j["kind"] == "migrate_name"]

    def test_a_dry_run_answers_the_plan_and_changes_nothing(self):
        res = self.migrate()

        self.assertEqual(res.status_code, 200, res.text)
        body = res.json()
        self.assertTrue(body["dry_run"])
        self.assertEqual((body["old_prefix"], body["new_prefix"]), (OLD, NEW))
        (target,) = body["targets"]
        self.assertEqual(target["version"], "1.2.3")
        self.assertEqual(target["old"], {"stack": f"{OLD}-prod"})
        self.assertEqual(list(self.account.stacks), [f"{OLD}-prod"])
        self.assertEqual(self.jobs(), [])

    def test_the_target_lists_the_scopes_it_would_move(self):
        res = self.client.get(f"{BASE}/deploy-targets", headers=self.h())

        self.assertEqual(res.json()["targets"][0]["legacy_names"], ["prod"])

    def test_it_deploys_checks_and_records_the_new_name_before_deleting_the_old(self):
        res = self.migrate(dry_run=False)

        self.assertEqual(res.status_code, 202, res.text)
        self.work()

        job = self.job(res.json()["job"])
        self.assertEqual(job["status"], "done", job)
        self.assertEqual(job["kind"], "migrate_name")
        self.assertEqual(job["by"], "Ana")
        self.assertEqual(
            job["result"]["targets"][0]["url"], f"https://{NEW}-prod.example"
        )
        self.assertEqual(self.account.stacks, {f"{NEW}-prod": stack_of("1.2.3")})
        self.assertEqual(self.legacy(), {})
        row = self.newest()
        self.assertEqual(
            (row["target"], row["stage"], row["version"], row["status"], row["url"]),
            ("api", "prod", "1.2.3", "success", f"https://{NEW}-prod.example"),
        )
        events = self.client.get(
            f"{BASE}/deployments/{row['id']}/events", headers=self.h()
        ).json()
        self.assertEqual(events[0]["kind"], "migrate_name")
        self.assertEqual(
            self.client.get(f"{BASE}/deploy-targets", headers=self.h()).json()[
                "targets"
            ][0]["legacy_names"],
            [],
        )

    def test_a_scope_on_the_readable_names_is_refused(self):
        res = self.migrate("dev", dry_run=False)

        self.assertEqual(res.status_code, 400, res.text)
        self.assertIn("already uses the readable names", res.json()["detail"])
        self.assertEqual(self.jobs(), [])

    def test_a_custom_domain_the_old_stack_owns_refuses_with_the_reason(self):
        self.account.stacks[f"{OLD}-prod"]["domains"] = "api.example.com"

        for dry_run in (True, False):
            with self.subTest(dry_run=dry_run):
                res = self.migrate(dry_run=dry_run)

                self.assertEqual(res.status_code, 409, res.text)
                self.assertIn("api.example.com", res.json()["detail"])

        self.assertEqual(list(self.account.stacks), [f"{OLD}-prod"])
        self.assertEqual(self.jobs(), [])
        self.assertEqual(self.legacy(), {"prod": OLD})

    def test_a_plugin_that_cannot_say_which_domains_it_owns_refuses(self):
        self.account.reports_domains = False

        res = self.migrate()

        self.assertEqual(res.status_code, 409, res.text)
        self.assertIn("update its plugin", res.json()["detail"])

    def test_an_old_stack_that_holds_data_refuses_naming_what_would_be_lost(self):
        self.account.stacks[f"{OLD}-prod"]["resources"] = (
            "AWS::DynamoDB::Table,AWS::Lambda::Function,AWS::RDS::DBInstance,AWS::S3::Bucket"
        )

        for dry_run in (True, False):
            with self.subTest(dry_run=dry_run):
                res = self.migrate(dry_run=dry_run)

                self.assertEqual(res.status_code, 409, res.text)
                detail = res.json()["detail"]
                self.assertIn(
                    "AWS::DynamoDB::Table, AWS::RDS::DBInstance, AWS::S3::Bucket",
                    detail,
                )
                self.assertNotIn("AWS::Lambda::Function", detail)

        self.assertEqual(list(self.account.stacks), [f"{OLD}-prod"])
        self.assertEqual(self.jobs(), [])
        self.assertEqual(self.legacy(), {"prod": OLD})

    def test_every_kind_of_stateful_resource_refuses(self):
        for kind in (
            "AWS::DynamoDB::Table",
            "AWS::DynamoDB::GlobalTable",
            "AWS::S3::Bucket",
            "AWS::SQS::Queue",
            "AWS::Kinesis::Stream",
            "AWS::RDS::DBCluster",
            "AWS::EFS::FileSystem",
            "AWS::ElastiCache::CacheCluster",
            "AWS::CloudFormation::Stack",
        ):
            with self.subTest(kind=kind):
                self.account.stacks[f"{OLD}-prod"]["resources"] = kind

                res = self.migrate()

                self.assertEqual(res.status_code, 409, res.text)
                self.assertIn(kind, res.json()["detail"])

    def test_a_stateless_old_stack_is_planned(self):
        res = self.migrate()

        self.assertEqual(res.status_code, 200, res.text)
        self.assertEqual(res.json()["targets"][0]["old"], {"stack": f"{OLD}-prod"})

    def test_a_plugin_that_cannot_say_what_its_old_stack_holds_refuses(self):
        self.account.reports_resources = False

        res = self.migrate()

        self.assertEqual(res.status_code, 409, res.text)
        self.assertIn("update its plugin", res.json()["detail"])

    def test_a_failed_health_check_leaves_the_old_resources_serving(self):
        self.account.healthy = False

        res = self.migrate(dry_run=False)
        self.work()

        job = self.job(res.json()["job"])
        self.assertEqual(job["status"], "failed", job)
        self.assertIn("502", job["error"])
        self.assertIn("were not touched", job["error"])
        self.assertIn(f"{OLD}-prod", self.account.stacks)
        self.assertEqual(self.legacy(), {"prod": OLD})
        row = self.newest()
        self.assertEqual((row["status"], row["job_id"]), ("failure", job["id"]))

    def test_a_failed_deletion_keeps_the_scope_on_the_old_name_to_run_again(self):
        self.account.delete_fails = True

        res = self.migrate(dry_run=False)
        self.work()

        job = self.job(res.json()["job"])
        self.assertEqual(job["status"], "failed", job)
        self.assertIn("run Migrate name again", job["error"])
        self.assertIn(f"{OLD}-prod", self.account.stacks)
        self.assertEqual(self.legacy(), {"prod": OLD})
        self.assertEqual(self.newest()["url"], f"https://{NEW}-prod.example")

    def test_a_target_that_does_not_serve_the_scope_is_refused(self):
        res = self.client.post(
            f"{BASE}/deploy-targets/web/migrate-name",
            json={"scope": "prod"},
            headers=self.h(),
        )

        self.assertEqual(res.status_code, 400, res.text)


if __name__ == "__main__":
    unittest.main()
