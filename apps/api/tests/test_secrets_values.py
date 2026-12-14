"""A secret value leaves the platform only through the runtime routes, to a runtime token: no other route can answer one, and no write leaves it in logs, the access log, audit or error text."""

from __future__ import annotations

import logging
import typing
import unittest
from unittest import mock

from action_platform.core.secrets import SecretBackendError
from action_platform.testing.secrets import MemorySecretBackend
from tests.secrets_support import SECRETS, VALUE, SecretsCase

try:
    from fastapi.testclient import TestClient
except ImportError:
    TestClient = None

RUNTIME = "/api/v1/runtime/"
TOKENS = SECRETS + "/runtime-tokens"


def answered(spec: dict, schema: typing.Any, seen: set[str] | None = None) -> set[str]:
    """Every property name a response schema can answer, following `$ref` into the components."""
    seen = set() if seen is None else seen

    if isinstance(schema, list):
        return {name for child in schema for name in answered(spec, child, seen)}

    if not isinstance(schema, dict):
        return set()

    ref = schema.get("$ref")

    if ref:
        if ref in seen:
            return set()

        seen.add(ref)
        name = ref.rsplit("/", 1)[-1]

        return answered(spec, spec["components"]["schemas"][name], seen)

    found = set(schema.get("properties", {}))

    if schema.get("format") == "password":
        found.add("SecretStr")

    for child in schema.values():
        found |= answered(spec, child, seen)

    return found


def operations(spec: dict, runtime: bool) -> list[tuple[str, str, dict]]:
    return [
        (path, method, op)
        for path, item in spec["paths"].items()
        if "/secrets" in path and path.startswith(RUNTIME) == runtime
        for method, op in item.items()
    ]


@unittest.skipUnless(TestClient, "fastapi is not installed")
class NoValueOutsideTheRuntimeTest(SecretsCase):
    def test_no_secrets_route_but_the_runtime_answers_a_value(self):
        spec = self.app.openapi()
        found = operations(spec, runtime=False)

        self.assertGreater(len(found), 10)

        for path, method, op in found:
            with self.subTest(path=path, method=method):
                fields = answered(spec, op.get("responses", {}))

                self.assertNotIn("value", fields)
                self.assertNotIn("SecretStr", fields)

    def test_the_runtime_routes_only_read_and_answer_values(self):
        spec = self.app.openapi()
        found = operations(spec, runtime=True)

        self.assertTrue(found)

        for path, method, op in found:
            self.assertEqual(method, "get", path)
            self.assertIn("value", answered(spec, op["responses"]), path)

    def test_the_runtime_refuses_a_session_and_an_api_token(self):
        self.ready()
        self.created(scopes=("dev",))
        issued = self.client.post(
            "/api/auth/tokens",
            json={"name": "cli", "scope": "read write release admin"},
            headers=self.h(),
        )

        self.assertEqual(issued.status_code, 201, issued.text)

        for token in (None, issued.json()["token"]):
            with self.subTest(token="session" if token is None else "api"):
                res = self.client.get(RUNTIME + "secrets", headers=self.h(token))

                self.assertEqual(res.status_code, 401, res.text)
                self.assertNotIn(VALUE, res.text)


@unittest.skipUnless(TestClient, "fastapi is not installed")
class NoValueInTracesTest(SecretsCase):
    def setUp(self):
        super().setUp()
        self.ready()
        self.lines: list[str] = []
        handler = logging.Handler(logging.DEBUG)
        handler.emit = lambda record: self.lines.append(handler.format(record))
        root = logging.getLogger()
        level = root.level
        root.addHandler(handler)
        root.setLevel(logging.DEBUG)
        self.addCleanup(root.removeHandler, handler)
        self.addCleanup(root.setLevel, level)

    def stored(self) -> str:
        from sqlalchemy import select

        from app.shared.db import Base

        with self.app.state.db.session() as s:
            rows = [
                s.execute(select(table)).all() for table in Base.metadata.sorted_tables
            ]

        return repr(rows)

    def assert_nowhere(self, *answers) -> None:
        log = self.client.get(SECRETS + "/access-log", headers=self.h())

        self.assertNotIn(VALUE, "\n".join(self.lines))
        self.assertNotIn(VALUE, log.text)
        self.assertNotIn(VALUE, self.stored())

        for answer in answers:
            self.assertNotIn(VALUE, answer.text)

    def test_create_update_and_retry_leave_no_value(self):
        created = self.create()
        secret = created.json()["id"]
        updated = self.client.put(
            f"{SECRETS}/{secret}", json={"value": VALUE}, headers=self.h()
        )
        retried = self.client.post(
            f"{SECRETS}/{secret}/scopes/dev/retry",
            json={"value": VALUE},
            headers=self.h(),
        )

        self.assertEqual(
            (created.status_code, updated.status_code, retried.status_code),
            (201, 200, 200),
        )
        self.assert_nowhere(created, updated, retried)

    def test_a_backend_that_echoes_the_value_is_redacted(self):
        def leaky(backend, ref, value):
            raise SecretBackendError(f"refused {ref.name}={value}")

        with mock.patch.object(MemorySecretBackend, "put", leaky):
            created = self.create()
            secret = created.json()["id"]
            updated = self.client.put(
                f"{SECRETS}/{secret}", json={"value": VALUE}, headers=self.h()
            )
            retried = self.client.post(
                f"{SECRETS}/{secret}/scopes/dev/retry",
                json={"value": VALUE},
                headers=self.h(),
            )

        self.assertEqual(created.status_code, 201, created.text)
        self.assertIn("failed", created.text)
        self.assert_nowhere(created, updated, retried)
