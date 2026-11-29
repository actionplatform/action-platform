"""action_platform.core.assume_role — an AWS refusal to assume the role says which token is not trusted by which role."""

import base64
import json
import unittest
from pathlib import Path

from action_platform.core.assume_role import (
    denied,
    explain,
    explain_in,
    explained_check,
    explained_result,
    explaining,
    role_in,
)
from action_platform.core.context import Check, Context, DeployResult
from action_platform.core.exception import DeployError

RAW = "aws sts failed: An error occurred (AccessDenied) when calling the AssumeRoleWithWebIdentity operation: Not authorized to perform sts:AssumeRoleWithWebIdentity"
ROLE = "arn:aws:iam::123456789012:role/action-platform/ActionPlatformDeploy"


def token(sub: str) -> str:
    body = base64.urlsafe_b64encode(json.dumps({"sub": sub}).encode()).decode()

    return f"h.{body.rstrip('=')}.s"


def context(**env) -> Context:
    ctx = Context(repo_root=Path("."), env=env)
    ctx.identity = lambda audience: token("org:acme:project:web:app:demo")

    return ctx


class ExplainTest(unittest.TestCase):
    def test_a_denied_assume_names_the_sub_the_role_and_the_page(self):
        got = explain(RAW, "org:acme:project:web:app:demo", ROLE, "https://ap.test/")

        self.assertEqual(
            got,
            f"the token's sub org:acme:… is not trusted by {ROLE}; add acme to the connect stack's Organizations. Connect page: https://ap.test/connect/deploy",
        )

    def test_without_a_subject_it_still_points_at_the_connect_stack(self):
        got = explain(RAW)

        self.assertIn("add this organization to the connect stack's Organizations", got)
        self.assertIn("/connect/deploy", got)

    def test_any_other_error_is_left_alone(self):
        other = "aws sts failed: ExpiredToken"

        self.assertFalse(denied(other))
        self.assertEqual(explain(other, "org:acme:x", ROLE), other)

    def test_the_role_comes_from_the_message_then_the_connected_account(self):
        self.assertEqual(role_in(f"denied for {ROLE} here", {}), ROLE)
        self.assertEqual(role_in(RAW, {"AP_AWS_LAMBDA_ROLE_ARN": "123456789012"}), ROLE)
        self.assertEqual(role_in(RAW, {}), "")


class ContextTest(unittest.TestCase):
    def test_the_token_the_deploy_carries_gives_the_subject(self):
        got = explain_in(context(AP_PUBLIC_URL="https://ap.test"), RAW)

        self.assertIn("org:acme:… is not trusted by the deploy role", got)
        self.assertIn("https://ap.test/connect/deploy", got)

    def test_a_failed_check_is_rewritten_and_a_passing_one_is_not(self):
        ctx = context()

        self.assertIn(
            "Organizations",
            explained_check(ctx, Check("aws.credentials", False, RAW)).detail,
        )
        self.assertEqual(
            explained_check(ctx, Check("aws.credentials", True, RAW)).detail, RAW
        )

    def test_a_failed_result_is_rewritten(self):
        ctx = context()
        failed = DeployResult(ok=False, target="aws", version="1", error=RAW)

        self.assertIn("Organizations", explained_result(ctx, failed).error)

    def test_a_raised_refusal_keeps_its_class_and_gains_the_explanation(self):
        ctx = context()

        def boom():
            raise DeployError(RAW)

        with self.assertRaises(DeployError) as raised:
            explaining(ctx, boom)

        self.assertIn("Organizations", str(raised.exception))
        self.assertNotIn("AccessDenied", str(raised.exception))

    def test_another_error_passes_through(self):
        def boom():
            raise DeployError("no template")

        with self.assertRaises(DeployError) as raised:
            explaining(context(), boom)

        self.assertEqual(str(raised.exception), "no template")


if __name__ == "__main__":
    unittest.main()
