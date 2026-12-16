from __future__ import annotations

import re
import unittest
from pathlib import Path

from action_platform.core.access import (
    DOMAINS,
    GRANTS,
    LEGACY_PERMISSIONS,
    OWNER_ONLY,
    PERMISSIONS,
    REGISTRY,
    RISKS,
    SCOPE_PERMISSIONS,
    can,
    catalog,
)
from tests.roles import RoleCase

try:
    from fastapi.testclient import TestClient
except ImportError:
    TestClient = None

ROOT = Path(__file__).resolve().parents[3]
PYTHON_SOURCES = (ROOT / "apps" / "api" / "app", ROOT / "action_platform")
WEB_SOURCES = tuple(
    ROOT / "apps" / "web" / d for d in ("app", "components", "features", "lib")
)
PYTHON_USES = (
    re.compile(
        r"\b(?:allowed|permitted|require_org|allows|may|can|scope_allows)\([^()]*?\"([a-z]+\.[a-z_]+)\""
    ),
    re.compile(r"\bMANAGE\s*=\s*\"([a-z]+\.[a-z_]+)\""),
)
WEB_USES = (
    re.compile(r"\b(?:grants|permissions|can)\[\"([a-z]+\.[a-z_]+)\"\]"),
    re.compile(r"\bpermission:\s*\"([a-z]+\.[a-z_]+)\""),
)
KNOWN = set(PERMISSIONS) | set(LEGACY_PERMISSIONS)


def uses(roots: tuple[Path, ...], suffixes: tuple[str, ...], patterns) -> dict:
    found: dict[str, list[str]] = {}

    for root in roots:
        if not root.exists():
            continue

        for path in root.rglob("*"):
            if path.suffix not in suffixes or "node_modules" in path.parts:
                continue

            text = path.read_text(encoding="utf-8", errors="ignore")

            for pattern in patterns:
                for name in pattern.findall(text):
                    found.setdefault(name, []).append(str(path.relative_to(ROOT)))

    return found


class RegistryTest(unittest.TestCase):
    def test_every_permission_is_declared_once_with_a_domain_and_risk(self):
        ids = [p.id for p in REGISTRY]
        domains = {d.id for d in DOMAINS}

        self.assertEqual(len(ids), len(set(ids)))

        for p in REGISTRY:
            with self.subTest(permission=p.id):
                self.assertRegex(p.id, r"^[a-z]+\.[a-z_]+$")
                self.assertIn(p.domain, domains)
                self.assertIn(p.risk, RISKS)
                self.assertTrue(p.title and p.description)

    def test_roles_and_scopes_grant_only_registered_permissions(self):
        for role, granted in GRANTS.items():
            with self.subTest(role=role):
                self.assertLessEqual(set(granted), set(PERMISSIONS))

        for scope, granted in SCOPE_PERMISSIONS.items():
            with self.subTest(scope=scope):
                self.assertLessEqual(set(granted), set(PERMISSIONS))

    def test_routes_name_only_registered_permissions(self):
        found = uses(PYTHON_SOURCES, (".py",), PYTHON_USES)

        self.assertIn("connect.manage", found)
        self.assertIn("settings.manage", found)
        self.assertEqual(
            {name: files for name, files in found.items() if name not in KNOWN}, {}
        )

    def test_pages_name_only_registered_permissions(self):
        found = uses(WEB_SOURCES, (".ts", ".tsx"), WEB_USES)

        self.assertEqual(
            {name: files for name, files in found.items() if name not in KNOWN}, {}
        )

    def test_connect_and_settings_belong_to_the_owner_alone(self):
        for permission in OWNER_ONLY:
            with self.subTest(permission=permission):
                self.assertTrue(can("owner", permission))
                self.assertEqual([r for r in GRANTS if can(r, permission)], ["owner"])

        self.assertTrue(can("admin", "org.manage"))
        self.assertEqual(set(GRANTS["owner"]) - set(GRANTS["admin"]), set(OWNER_ONLY))

    def test_the_catalog_describes_every_permission(self):
        rows = catalog()

        self.assertEqual([p["id"] for p in rows["permissions"]], list(PERMISSIONS))
        self.assertEqual({d["id"] for d in rows["domains"]}, {d.id for d in DOMAINS})
        self.assertTrue(
            all({"domain", "title", "risk"} <= set(p) for p in rows["permissions"])
        )


@unittest.skipUnless(TestClient, "fastapi is not installed")
class OwnerOnlyRoutesTest(RoleCase):
    def calls(self) -> dict[str, int]:
        return {
            "rename": self.client.patch(
                "/api/v1/organization", json={"name": "Acme 2"}, headers=self.h()
            ).status_code,
            "timezone": self.client.put(
                "/api/v1/settings/timezone",
                json={"timezone": "UTC"},
                headers=self.h(),
            ).status_code,
            "ci host": self.client.post(
                "/api/v1/ci-hosts",
                json={
                    "kind": "jenkins",
                    "base_url": "https://ci.acme.io/",
                    "token": "tok",
                    "username": "ada",
                },
                headers=self.h(),
            ).status_code,
            "oauth apps": self.client.get(
                "/api/v1/oauth/apps", headers=self.h()
            ).status_code,
            "secrets policy": self.client.get(
                "/api/v1/services/secrets/policy", headers=self.h()
            ).status_code,
        }

    def test_an_admin_reaches_neither_connect_nor_settings(self):
        self.as_role("admin")

        self.assertEqual(set(self.calls().values()), {403})

        res = self.client.get("/api/v1/invitations", headers=self.h())
        self.assertEqual(res.status_code, 200, res.text)

    def test_an_owner_reaches_both(self):
        self.as_role("owner")

        self.assertNotIn(403, self.calls().values())
