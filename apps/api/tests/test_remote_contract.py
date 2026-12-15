"""The remote client and the MCP answer models stay level with the API's OpenAPI document: every path the client calls exists, every model names only fields the API sends."""

from __future__ import annotations

import importlib
import inspect
import pkgutil
import re
import unittest

from action_platform.remote import client as remote_client, resources, schemas
from action_platform.testing.fixtures import TempCase
from tests.support import migrated_url

try:
    from fastapi.testclient import TestClient
except ImportError:
    TestClient = None

CALL = re.compile(
    r'self\._call\(\s*"(GET|POST|PUT|DELETE|PATCH)",\s*f?"([^"]+)"', re.DOTALL
)
PARAM = re.compile(r"\{[^}]+\}")
ANY_PROJECT = re.compile(r"/projects/-(/|$)")

SHARED = {
    "AiDropped": "AiDropped",
    "AiTaskJob": "AiTaskJob",
    "AiTaskOutcome": "AiTaskOutcome",
    "AiTaskStarted": "AiTaskStarted",
    "AiTaskUsage": "AiTaskUsage",
    "AiFixQueued": "AiFixQueued",
    "AiFixRun": "AiFixRunView",
    "AppDetail": "AppDetail",
    "AppEntry": "AppEntry",
    "AppHost": "AppHostRequest",
    "AppRow": "AppRow",
    "BackMergeView": "BackMergeView",
    "ChangeRun": "ChangeRunView",
    "BranchRow": "BranchStatus",
    "Prune": "Prune",
    "PruneItem": "PruneItem",
    "AppPrune": "AppPrune",
    "BranchStarted": "BranchResult",
    "BranchPushed": "BranchPushed",
    "PushedPullRequest": "PushedPullRequest",
    "CheckedOut": "CheckedOut",
    "CiHostRow": "CiHostRow",
    "CiCheck": "CiCheck",
    "CiChecks": "CiChecks",
    "CiJob": "CiJob",
    "CiJobError": "CiJobError",
    "CiLink": "CiLink",
    "CiLogChunk": "CiLogChunk",
    "CiPipelineRun": "CiPipelineRun",
    "CiPipelines": "CiPipelines",
    "CiRunRow": "CiRunRow",
    "CiRuns": "CiRuns",
    "CiStarted": "CiStarted",
    "Commit": "Commit",
    "ContextEntries": "Entries",
    "ContextEntry": "EntryView",
    "ConnectionResult": "ConnectionResult",
    "Deployments": "Deployments",
    "DeploymentRow": "DeploymentRow",
    "DeployResult": "DeployResult",
    "DeployTargetRow": "TargetRow",
    "Diagnosis": "Diagnosis",
    "ApprovalApprover": "RequestApprover",
    "ApprovalCounts": "ApprovalCounts",
    "ApprovalDecision": "RequestDecision",
    "ApprovalRequest": "ApprovalRequestView",
    "Approvals": "ApprovalList",
    "FreezeRow": "FreezeView",
    "Freezes": "Freezes",
    "GitflowReport": "GitflowReport",
    "HostRow": "HostRow",
    "ImportOrganization": "ImportOrganization",
    "ImportOrganizations": "ImportOrganizations",
    "ImportPerson": "ImportPerson",
    "ImportPreview": "ImportPreview",
    "ImportProject": "ImportProject",
    "ImportRepository": "ImportRepository",
    "ImportTeam": "ImportTeam",
    "Insights": "Insights",
    "InvitationRow": "InvitationRow",
    "Job": "JobOut",
    "JobLogs": "JobLogsOut",
    "JobQueued": "ImportQueued",
    "LogLine": "LogLine",
    "Me": "Me",
    "MemberRow": "MemberRow",
    "NameMove": "NameMoveView",
    "NameMoveTarget": "NameMoveTarget",
    "ObservationView": "ObservationView",
    "ObserveLimits": "ObserveLimits",
    "ObserveView": "ObserveView",
    "OrganizationRow": "OrganizationRow",
    "AppSecurity": "AppSecurity",
    "AppSecurityList": "AppSecurityList",
    "ProjectSecurity": "ProjectSecurity",
    "SecurityScanQueued": "SecurityScanQueued",
    "SecuritySummary": "SecuritySummary",
    "Vulnerability": "Vulnerability",
    "VulnerableApp": "VulnerableApp",
    "PluginOptions": "PluginOptions",
    "ProjectRow": "ProjectRow",
    "ProjectInstallPlan": "ProjectInstallPlan",
    "ProjectInstallPlanApp": "ProjectInstallPlanApp",
    "PullRequestPlan": "PullRequestProposal",
    "ReadinessCheck": "ReadinessCheck",
    "ReadinessQueued": "ReadinessQueued",
    "ReadinessRow": "ReadinessRow",
    "ReleasePreview": "ReleasePreview",
    "ReleaseRow": "Release",
    "ScopeRow": "ScopeRow",
    "Scopes": "Scopes",
    "SyncDevelopPreview": "SyncDevelopPreview",
    "TeamRow": "TeamRow",
    "Version": "Version",
}


@unittest.skipUnless(TestClient, "fastapi is not installed")
class RemoteContractTest(TempCase):
    maxDiff = None

    def setUp(self):
        super().setUp()
        from app.api.app import build

        self.setenv("AP_HOME", str(self.tmp_path / "home"))
        self.spec = build(
            token="shared",
            database_url=migrated_url(self.tmp_path / "c.db"),
            auth_secret="s3cret",
            public_url="https://ap.example.com",
        ).openapi()

    def _templates(self) -> set[str]:
        return {
            PARAM.sub("{}", path.removeprefix("/api/v1").removeprefix("/api"))
            for path in self.spec["paths"]
        }

    def test_every_remote_path_exists(self):
        source = "\n".join(
            inspect.getsource(module)
            for module in (
                remote_client,
                *(
                    importlib.import_module(f"{resources.__name__}.{name}")
                    for _, name, _ in pkgutil.iter_modules(resources.__path__)
                ),
            )
        )
        known = self._templates()
        missing = []

        for method, path in CALL.findall(source):
            template = ANY_PROJECT.sub(
                r"/projects/{}\1",
                PARAM.sub("{}", "/" + path.split("?")[0].lstrip("/")),
            )

            if template not in known:
                missing.append(f"{method} {path}")

        self.assertEqual(
            missing, [], f"remote.client calls paths the API does not serve: {missing}"
        )

    def test_shared_models_name_only_fields_the_api_sends(self):
        components = self.spec["components"]["schemas"]
        problems = []

        for name, api_name in sorted(SHARED.items()):
            model = getattr(schemas, name, None)
            api = components.get(api_name)

            if model is None or api is None:
                problems.append(
                    f"{name}: {'model' if model is None else 'API schema'} missing"
                )
                continue

            extra = set(model.model_fields) - set(api.get("properties", {}))

            if extra and model.model_config.get("extra") != "allow":
                problems.append(f"{name}: fields the API never sends: {sorted(extra)}")

            for required in api.get("required", []):
                if required not in model.model_fields:
                    problems.append(
                        f"{name}: API requires {required!r}, model lacks it"
                    )

        self.assertEqual(problems, [])
