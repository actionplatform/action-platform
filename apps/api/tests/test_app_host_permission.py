"""Changing which code host an app's clone uses needs project.manage."""

from __future__ import annotations

from tests.roles import MANAGERS, ROLES, RoleCase

HOST = "/api/v1/projects/p1/apps/a1/host"


class AppHostPermissionTest(RoleCase):
    def setUp(self):
        super().setUp()
        from app.core.auth.crypto import Sealer
        from app.core.db.models import SourceHost

        self.register()

        with self.app.state.db.session() as s:
            s.add(
                SourceHost(
                    id="h1",
                    organization_id=self.org["id"],
                    kind="github",
                    name="GitHub",
                    token_encrypted=Sealer(self.app.state.secrets).seal("t"),
                )
            )

    def put(self, token: str | None = None) -> int:
        return self.client.put(
            HOST, json={"source_host_id": "h1"}, headers=self.h(token)
        ).status_code

    def test_only_a_role_that_manages_the_project_changes_the_host(self):
        for role in ROLES:
            with self.subTest(role=role):
                self.as_role(role)

                self.assertEqual(self.put(), self.expected(role, MANAGERS))

    def test_a_token_without_the_admin_scope_cannot_change_it(self):
        self.assertEqual(self.put(self.token("read write release")), 403)
        self.assertEqual(self.put(self.token("read write release admin")), 200)

    def test_a_user_of_another_organization_does_not_find_the_app(self):
        self.assertEqual(self.put(self.outsider()), 404)
