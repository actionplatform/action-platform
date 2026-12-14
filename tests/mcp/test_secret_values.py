"""No remote schema, CLI command or MCP tool of secrets can carry a secret value, and no MCP tool hands out a runtime token."""

from __future__ import annotations

import asyncio
import inspect
import typing
import unittest

from pydantic import BaseModel, SecretStr

from action_platform.remote.schemas import secrets as remote_schemas
from tests.mcp.support import HAS_MCP
from tests.mcp.tools.test_remote import FakeRemote

SECRET_TOOLS = ("secrets_", "services_secrets_")


def carries_value(annotation: typing.Any, seen: set[type] | None = None) -> list[str]:
    seen = set() if seen is None else seen

    if annotation is SecretStr:
        return ["SecretStr"]

    if isinstance(annotation, type) and issubclass(annotation, BaseModel):
        if annotation in seen:
            return []

        seen.add(annotation)
        found = (
            [f"{annotation.__name__}.value"]
            if "value" in annotation.model_fields
            else []
        )

        for name, field in annotation.model_fields.items():
            found += [
                f"{annotation.__name__}.{name}>{p}"
                for p in carries_value(field.annotation, seen)
            ]

        return found

    return [p for arg in typing.get_args(annotation) for p in carries_value(arg, seen)]


def properties(schema: typing.Any) -> set[str]:
    if isinstance(schema, dict):
        found = set(schema.get("properties", {}))

        for child in schema.values():
            found |= properties(child)

        return found

    if isinstance(schema, list):
        return {name for child in schema for name in properties(child)}

    return set()


class RemoteSchemasTest(unittest.TestCase):
    def test_no_remote_secrets_schema_has_a_value(self):
        models = [
            m
            for _, m in inspect.getmembers(remote_schemas, inspect.isclass)
            if issubclass(m, BaseModel) and m.__module__ == remote_schemas.__name__
        ]

        self.assertTrue(models)

        for model in models:
            with self.subTest(model=model.__name__):
                self.assertEqual(carries_value(model), [])


@unittest.skipUnless(HAS_MCP, "mcp is not installed")
class SecretToolsTest(unittest.TestCase):
    def setUp(self):
        from action_platform.mcp.server import MCPServer
        from action_platform.mcp.tools import remote as remote_tools

        server = MCPServer("action-platform")
        remote_tools.register(server, FakeRemote(), True)
        self.tools = {
            t.name: t
            for t in asyncio.run(server.list_tools())
            if t.name.startswith(SECRET_TOOLS)
        }

    def test_no_secrets_tool_answers_a_value(self):
        self.assertIn("services_secrets_get", self.tools)

        for name, tool in self.tools.items():
            with self.subTest(tool=name):
                self.assertNotIn("value", properties(tool.output_schema or {}))

    def test_no_tool_issues_a_runtime_token(self):
        self.assertNotIn("secrets_issue", self.tools)
        self.assertNotIn("services_secrets_tokens_create", self.tools)

        for name, tool in self.tools.items():
            with self.subTest(tool=name):
                self.assertNotIn("token", properties(tool.output_schema or {}))
