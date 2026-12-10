"""action_platform.mcp.profiles — one remote server acting on several profiles."""

from __future__ import annotations

import asyncio
import json
import os
import unittest
from unittest import mock

from tests.mcp.support import HAS_MCP
from tests.support import TempCase

if HAS_MCP:
    from mcp.server.mcpserver.exceptions import ToolError

    from action_platform.mcp import server
    from action_platform.remote import credentials

CLOUD = "https://cloud.example.test"
OTHER = "https://other.example.test"


@unittest.skipUnless(HAS_MCP, "mcp is not installed")
class ProfilesTest(TempCase):
    def setUp(self):
        super().setUp()
        self.delenv("AP_MCP_PROFILES")
        self.sent: list[tuple[str, str | None]] = []
        self.login("cloud", CLOUD, "cloud-token")
        self.login("other", OTHER, "other-token")
        patch = mock.patch(
            "action_platform.remote.client._request", side_effect=self.fake
        )
        patch.start()
        self.addCleanup(patch.stop)

    def login(self, profile: str, server_url: str, token: str) -> None:
        os.environ["AP_PROFILE"] = profile
        credentials.save(credentials.Credentials(server_url, token, "read"))
        del os.environ["AP_PROFILE"]

    def fake(self, method, url, body=None, token=None, **kwargs):
        self.sent.append((url.split("?")[0], token))

        if url.split("?")[0].endswith("/me"):
            return {"user": {"name": "ana"}, "permissions": {"app.read": True}}

        return []

    def schemas(self, mcp) -> dict:
        return {t.name: t.input_schema for t in asyncio.run(mcp.list_tools())}

    def call(self, mcp, name: str, **kwargs):
        result = asyncio.run(mcp.call_tool(name, kwargs))

        if result.structured_content:
            return result.structured_content.get("result", result.structured_content)

        return json.loads(result.content[0].text)

    def test_one_profile_keeps_the_schemas_and_acts_on_that_profile(self):
        self.login("", CLOUD, "default-token")
        plain = self.schemas(server.build(""))
        one = server.build(profiles=["other"])

        self.assertEqual(self.schemas(one), plain)
        self.assertNotIn("profile", plain["list_projects"]["properties"])

        self.call(one, "list_projects")

        self.assertEqual(self.sent[-1], (f"{OTHER}/api/v1/projects", "other-token"))

    def test_every_remote_tool_takes_profile_with_two(self):
        tools = self.schemas(server.build(profiles=["cloud", "other"]))

        for name, schema in tools.items():
            if name in ("gitflow_rules", "branches_rules"):
                continue

            with self.subTest(tool=name):
                self.assertIn("profile", schema["properties"])
                self.assertNotIn("profile", schema.get("required", []))

    def test_default_is_the_first_profile(self):
        mcp = server.build(profiles=["other", "cloud"])

        self.call(mcp, "list_projects")

        self.assertEqual(self.sent[-1], (f"{OTHER}/api/v1/projects", "other-token"))

    def test_profile_picks_server_and_token(self):
        mcp = server.build(profiles=["cloud", "other"])

        self.call(mcp, "list_projects", profile="other")
        self.call(mcp, "list_projects", profile="cloud")

        self.assertEqual(
            self.sent,
            [
                (f"{OTHER}/api/v1/projects", "other-token"),
                (f"{CLOUD}/api/v1/projects", "cloud-token"),
            ],
        )

    def test_unknown_profile_is_refused_with_the_valid_names(self):
        mcp = server.build(profiles=["cloud", "other"])

        with self.assertRaises(ToolError) as caught:
            self.call(mcp, "list_projects", profile="nope")

        self.assertIn("'nope'", str(caught.exception))
        self.assertIn("cloud, other", str(caught.exception))
        self.assertEqual(self.sent, [])

    def test_profile_not_logged_in_is_refused_without_falling_back(self):
        mcp = server.build(profiles=["cloud", "absent"])

        with self.assertRaises(ToolError) as caught:
            self.call(mcp, "list_projects", profile="absent")

        self.assertIn("action-platform --profile absent login", str(caught.exception))
        self.assertEqual(self.sent, [])

    def test_whoami_lists_every_profile_without_tokens(self):
        mcp = server.build(profiles=["cloud", "absent"])

        answer = self.call(mcp, "whoami")

        self.assertEqual(answer["server"], CLOUD)
        self.assertEqual(answer["profile"], "cloud")
        self.assertEqual(
            answer["profiles"],
            [
                {"name": "cloud", "server": CLOUD, "logged_in": True, "default": True},
                {
                    "name": "absent",
                    "server": None,
                    "logged_in": False,
                    "default": False,
                },
            ],
        )
        self.assertNotIn("token", json.dumps(answer))

    def test_whoami_on_a_profile_not_logged_in_still_lists_the_profiles(self):
        mcp = server.build(profiles=["absent", "cloud"])

        with self.assertRaises(ToolError) as caught:
            self.call(mcp, "whoami")

        message = str(caught.exception)

        self.assertIn("action-platform --profile absent login", message)
        self.assertIn(f"cloud ({CLOUD})", message)
        self.assertIn("absent (not logged in)", message)
        self.assertNotIn("token", message)


@unittest.skipUnless(HAS_MCP, "mcp is not installed")
class ProfileArgsTest(TempCase):
    def test_no_profile_stays_local(self):
        self.delenv("AP_MCP_PROFILES")

        self.assertEqual(server.parse_args([]).profile, [])

    def test_profile_repeats_in_order_once(self):
        args = server.parse_args(["--profile", "b", "--profile", "a", "--profile", "b"])

        self.assertEqual(args.profile, ["b", "a"])

    def test_env_lists_profiles_when_no_flag(self):
        self.setenv("AP_MCP_PROFILES", "cloud, other")

        self.assertEqual(server.parse_args([]).profile, ["cloud", "other"])
        self.assertEqual(server.parse_args(["--profile", "x"]).profile, ["x"])

    def test_invalid_profile_and_server_with_several_are_refused(self):
        for argv in (
            ["--profile", "../x"],
            ["--remote", CLOUD, "--profile", "a", "--profile", "b"],
        ):
            with (
                self.subTest(argv=argv),
                mock.patch("sys.stderr"),
                self.assertRaises(SystemExit),
            ):
                server.parse_args(argv)
