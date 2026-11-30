"""A commit straight onto a protected branch (`direct`) needs app.release; any other commit app.configure."""

from __future__ import annotations

from tests.roles import RELEASERS, ROLES, RoleCase

COMMIT = "/api/v1/projects/p1/apps/a1/commit"
DIRECT = {"message": "chore(platform): set the deploy target", "direct": True}
ON_BRANCH = {"message": "chore(platform): set the deploy target"}


class DirectCommitTest(RoleCase):
    def setUp(self):
        super().setUp()
        self.register()

    def commit(self, body: dict, token: str | None = None) -> int:
        return self.client.post(COMMIT, json=body, headers=self.h(token)).status_code

    def test_a_direct_commit_needs_release_permission(self):
        for role in ROLES:
            with self.subTest(role=role):
                self.as_role(role)

                self.assertEqual(
                    self.commit(DIRECT), self.expected(role, RELEASERS, ok=409)
                )

    def test_a_commit_that_is_not_direct_needs_configure_only(self):
        for role in ROLES:
            with self.subTest(role=role):
                self.as_role(role)

                self.assertEqual(
                    self.commit(ON_BRANCH),
                    self.expected(role, (*RELEASERS, "developer"), ok=409),
                )

    def test_a_write_token_cannot_commit_directly(self):
        self.assertEqual(self.commit(DIRECT, self.token("read write")), 403)
        self.assertEqual(self.commit(DIRECT, self.token("read write release")), 409)
