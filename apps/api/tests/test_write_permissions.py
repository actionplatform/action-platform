"""Every write needs a permission: each POST, PUT, PATCH or DELETE rule of the gate names one, and each /api/v1 write route checks one in its handler, unless listed below with the reason it does not."""

from __future__ import annotations

import ast
import inspect
import sys
import textwrap
import unittest
from collections.abc import Callable, Iterator
from typing import Any

from app.core.access.rules import RULES

try:
    from fastapi.routing import APIRoute

    from app.api.routes import router
except ImportError:
    APIRoute = None

WRITES = {"POST", "PUT", "PATCH", "DELETE"}
CHECKS = {
    "allowed",
    "permitted",
    "manageable",
    "team_managed",
    "require_org",
    "may",
    "allows",
    "owner",
    "may_leave",
}

OPEN_RULES: dict[str, str] = {}

CHECKED_ELSEWHERE = {
    "POST /api/v1/approvals/{request_id}/approve": "ApprovalRequests.decide: only an approver the policy resolved to, and not the requester while another exists",
    "POST /api/v1/approvals/{request_id}/reject": "ApprovalRequests.decide: only an approver the policy resolved to, and not the requester while another exists",
    "POST /api/v1/tokens": "TokenMinter clamps the scopes to what the caller's roles grant",
    "POST /api/v1/webhooks/github-app": "the code host calls it; the signature is the credential",
    "POST /api/v1/webhooks/{host_id}": "the code host calls it; its signature or token is the credential",
    "POST /api/v1/projects": "ProjectDirectory.owning_team asks for an admin or the team's maintainer",
    "POST /api/v1/apps/move": "AppMover.plan asks for project.manage on every source and the target",
    "POST /api/v1/apps/{app_id}/move": "AppMover.plan asks for project.manage on the source and the target",
    "POST /api/v1/agent-sessions": "the caller's own organization session: a member with a write token, and only their own unless an owner or admin",
    "POST /api/v1/agent-sessions/{session_id}/close": "the caller's own organization session: a member with a write token, and only their own unless an owner or admin",
    "POST /api/v1/agent-sessions/{session_id}/events": "the caller's own organization session: a member with a write token, and only their own unless an owner or admin",
    "POST /api/v1/feedback": "any signed-in caller may report; the report is redacted, rate limited and filed with the platform's own credentials",
}


def routes(found: Any) -> Iterator[Any]:
    for route in found:
        if isinstance(route, APIRoute):
            yield route
        elif hasattr(route, "original_router"):
            yield from routes(route.original_router.routes)
        elif hasattr(route, "routes"):
            yield from routes(route.routes)


def called(node: ast.Call) -> str | None:
    if isinstance(node.func, ast.Name):
        return node.func.id

    return node.func.attr if isinstance(node.func, ast.Attribute) else None


def checks(fn: Callable, seen: set[Callable]) -> bool:
    """Whether `fn`, or a function of its module it calls, checks a permission."""
    if fn in seen:
        return False

    seen.add(fn)
    module = sys.modules[fn.__module__]

    for node in ast.walk(ast.parse(textwrap.dedent(inspect.getsource(fn)))):
        if not isinstance(node, ast.Call):
            continue

        name = called(node)

        if name in CHECKS:
            return True

        if name == "project_of" and (
            len(node.args) >= 5 or any(k.arg == "permission" for k in node.keywords)
        ):
            return True

        local = getattr(module, name, None) if name else None

        if (
            inspect.isfunction(local)
            and local.__module__ == fn.__module__
            and checks(local, seen)
        ):
            return True

    return False


class GateRulesTest(unittest.TestCase):
    def test_every_write_rule_names_a_permission(self):
        open_rules = {
            f"{r.method} {r.pattern.pattern}"
            for r in RULES
            if r.method in WRITES and r.permission is None
        }

        self.assertEqual(open_rules, set(OPEN_RULES))

    def test_the_legacy_readiness_rule_needs_app_release(self):
        from app.core.access.rules import rule_for

        self.assertEqual(
            rule_for("POST", "apps/a1/readiness").permission, "app.release"
        )


@unittest.skipUnless(APIRoute, "fastapi is not installed")
class WriteRoutesTest(unittest.TestCase):
    def writes(self) -> dict[str, Callable]:
        return {
            f"{method} {route.path}": route.endpoint
            for route in routes(router.routes)
            if route.path.startswith("/api/v1/")
            for method in route.methods & WRITES
        }

    def test_every_v1_write_route_checks_a_permission(self):
        unchecked = {
            key
            for key, endpoint in self.writes().items()
            if not checks(endpoint, set())
        }

        self.assertEqual(unchecked, set(CHECKED_ELSEWHERE))

    def test_the_scan_sees_a_route_without_a_check(self):
        def open_route(caller):
            return caller.user

        def guarded(caller, org):
            allowed(caller, org, "org.manage")

        def allowed(*_):
            return None

        self.assertFalse(checks(open_route, set()))
        self.assertTrue(checks(guarded, set()))
