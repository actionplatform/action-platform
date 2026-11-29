from tests.support import counted_queries
from tests.test_access import GateCase

REQUEST_BOUND = 10


class CallerQueriesTest(GateCase):
    def me(self) -> list[str]:
        with counted_queries(self.app.state.db.engine) as statements:
            res = self.client.get("/api/v1/me", headers=self.h())

        self.assertEqual(res.status_code, 200, res.text)

        return statements

    def test_a_session_request_reads_its_organizations_and_user_once(self):
        statements = self.me()

        self.assertEqual(
            sum("FROM organization JOIN member" in s for s in statements), 1
        )
        self.assertFalse(
            any(s.startswith("SELECT member.role FROM member") for s in statements)
        )
        self.assertEqual(sum("FROM user WHERE user.id" in s for s in statements), 1)
        self.assertLessEqual(len(statements), REQUEST_BOUND)

    def test_the_session_keeps_the_active_organization_and_its_role(self):
        self.me()

        body = self.client.get("/api/v1/me", headers=self.h()).json()

        self.assertEqual(body["organization"]["id"], self.org["id"])
        self.assertEqual(body["role"], "owner")
