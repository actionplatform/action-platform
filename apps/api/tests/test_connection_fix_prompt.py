"""`/api/v1/connections/deploy/{plugin}/prompt`: the brief that makes a plugin connection pass its check, built from the last result, never with a secret."""

from __future__ import annotations

import unittest
from unittest import mock

from action_platform.abc import ConnectionCheck, Option, Plugin
from action_platform.plugins import registry
from tests.test_access import GateCase
from tests.test_briefs import MCPServer, ToolsExist

TOKEN = "eyJhbGciOiJSUzI1NiJ9.eyJzdWIiOiJvcmc6YWNtZSJ9.c2lnbmF0dXJlLXNpZ25hdHVyZQ"


class Lambda(Plugin):
    slug = "aws-lambda"
    name = "AWS Lambda"
    options = [
        Option(
            "role_arn",
            "AWS account ID",
            "text",
            help="Paste the account ID the command prints.",
            required=True,
            action_label="Connect AWS",
            action_url="https://console.aws.amazon.com/cloudshell/home",
            action_copy="aws cloudformation deploy --parameter-overrides IssuerUrl={issuer} Organization={organization}",
        )
    ]

    def register(self, surface):
        pass

    def check_connection(self, options, identity=None):
        return ConnectionCheck(
            "unauthorized",
            f"AccessDenied: Not authorized to perform sts:AssumeRoleWithWebIdentity with {TOKEN}",
            {
                "role": "arn:aws:iam::123456789012:role/action-platform/ActionPlatformDeploy",
                "subject": "org:acme:4f2c",
                "prefix": "ap-acme-",
            },
        )


class Dokploy(Plugin):
    slug = "dokploy"
    name = "Dokploy"
    options = [
        Option("url", "Dokploy URL", "url", required=True),
        Option(
            "api_key",
            "API key",
            "secret",
            help="Generated under Settings > API Keys in Dokploy.",
            required=True,
            action_label="Generate key in Dokploy",
            action_url="{url}/dashboard/settings/profile",
        ),
    ]

    def register(self, surface):
        pass

    def check_connection(self, options, identity=None):
        if options.get("api_key") == "down":
            return ConnectionCheck(
                "error",
                "connection refused",
                {
                    "url": options.get("url"),
                    "warning": "the key travels unencrypted over plain http",
                },
            )

        return ConnectionCheck(
            "unauthorized",
            f"401 Unauthorized for key {options.get('api_key')}",
            {"url": options.get("url"), "api_key": options.get("api_key")},
        )


class Plain(Plugin):
    slug = "plain"
    options = [Option("url", "URL")]

    def register(self, surface):
        pass


class ConnectionFixPromptTest(GateCase, ToolsExist):
    def setUp(self):
        super().setUp()
        registry.reset()
        self.addCleanup(registry.reset)
        found = [
            registry.Loaded(Lambda(), "apx-aws-lambda", "1.6.0"),
            registry.Loaded(Dokploy(), "apx-dokploy", "1.0.0"),
            registry.Loaded(Plain(), "apx-plain", "0.1.0"),
        ]
        patcher = mock.patch.object(
            registry.Plugins, "find", staticmethod(lambda known=None: found)
        )
        patcher.start()
        self.addCleanup(patcher.stop)

    def save(self, slug, **options):
        got = self.client.put(
            f"/api/v1/plugins/{slug}/options",
            json={"options": options},
            headers=self.h(),
        )
        self.assertEqual(got.status_code, 200, got.text)
        self.client.post(f"/api/v1/connections/deploy/{slug}/check", headers=self.h())

    def prompt(self, slug, json=False):
        headers = self.h()

        if json:
            headers["Accept"] = "application/json"

        return self.client.get(
            f"/api/v1/connections/deploy/{slug}/prompt", headers=headers
        )

    def test_aws_names_the_subject_the_prefix_and_the_trust_condition(self):
        self.save("aws-lambda", role_arn="123456789012")

        got = self.prompt("aws-lambda")

        self.assertEqual(got.status_code, 200, got.text)
        self.assertTrue(got.headers["content-type"].startswith("text/markdown"))
        text = got.text
        self.assertIn("Not authorized for this organization", text)
        self.assertIn("`org:acme:4f2c`", text)
        self.assertIn("`ap-acme-`", text)
        self.assertIn('"ap.example.com:sub": "org:acme:*"', text)
        self.assertIn('"aws:RequestTag/action-platform:prefix": "ap-acme-*"', text)
        self.assertIn("IssuerUrl=https://ap.example.com Organization=acme", text)
        self.assertIn("**Test**", text)
        self.assertIn("`test_connection` with `plugin=aws-lambda`", text)
        self.assertNotIn(TOKEN, text)
        self.assertIn("****", text)

    def test_dokploy_never_shows_the_key_and_points_at_where_to_make_one(self):
        self.save("dokploy", url="https://dok.example.com", api_key="sk-live-123")

        text = self.prompt("dokploy").text

        self.assertNotIn("sk-live-123", text)
        self.assertIn("`https://dok.example.com`", text)
        self.assertIn("<https://dok.example.com/dashboard/settings/profile>", text)
        self.assertIn("The service refused the saved API key", text)
        self.assertIn("never shown", text)

    def test_an_error_names_the_url_and_the_warning(self):
        self.save("dokploy", url="http://10.0.0.1:3000", api_key="down")

        text = self.prompt("dokploy").text

        self.assertIn("**Error**", text)
        self.assertIn("connection refused", text)
        self.assertIn("`http://10.0.0.1:3000` answers", text)
        self.assertIn("plain http", text)

    def test_never_checked_asks_to_configure(self):
        text = self.prompt("dokploy").text

        self.assertIn("Not tested yet", text)
        self.assertIn("fill Dokploy URL, API key", text)

    def test_json_answers_the_markdown(self):
        got = self.prompt("dokploy", json=True)

        self.assertEqual(got.status_code, 200)
        self.assertIn("# Fix the Dokploy connection of acme", got.json()["markdown"])

    def test_viewers_read_it_like_the_check(self):
        from app.core.db.models import Member

        self.save("dokploy", url="https://dok.example.com", api_key="k")

        with self.app.state.db.session() as s:
            s.query(Member).update({"role": "viewer"})

        self.client.get("/api/v1/me", headers=self.h())

        self.assertEqual(self.prompt("dokploy").status_code, 200)
        self.assertEqual(
            self.client.get(
                "/api/v1/connections/deploy/dokploy/check", headers=self.h()
            ).status_code,
            200,
        )

    def test_an_unknown_plugin_or_one_without_a_check_is_a_404(self):
        self.assertEqual(self.prompt("nope").status_code, 404)
        self.assertEqual(self.prompt("plain").status_code, 404)

    def test_without_a_session_it_is_refused(self):
        got = self.client.get("/api/v1/connections/deploy/dokploy/prompt")

        self.assertIn(got.status_code, (401, 403))

    @unittest.skipUnless(MCPServer, "mcp is not installed")
    def test_every_tool_it_names_exists(self):
        from app.services.integrations.plugins.prompt import ConnectionFixPrompt

        for plugin in (Lambda(), Dokploy()):
            builder = ConnectionFixPrompt("acme", "https://ap.example.com")
            answer = plugin.check_connection({"url": "https://d.test"})
            builder.build(
                plugin,
                {
                    "status": answer.status,
                    "detail": answer.detail,
                    "facts": answer.facts,
                    "checked_at": None,
                },
            )

            self.assertTrue(builder.tools)
            self.assertToolsExist(builder.tools)
