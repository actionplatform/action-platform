"""A session closed with a summary proposes a context entry for the app; only a person's explicit save puts it in the app's context, and a discard drops it."""

from __future__ import annotations

import unittest

from tests.roles import RoleCase

try:
    from fastapi.testclient import TestClient
except ImportError:
    TestClient = None

SESSIONS = "/api/v1/projects/p1/apps/a1/agent-sessions"
CONTEXT = "/api/v1/projects/p1/apps/a1/context"
PROPOSALS = CONTEXT + "/proposals"


@unittest.skipUnless(TestClient, "fastapi is not installed")
class SummaryTest(RoleCase):
    def setUp(self):
        super().setUp()
        self.register()
        self.as_role("owner")

    def close(self, summary: str | None = "Use the v2 endpoint; v1 times out.") -> dict:
        opened = self.client.post(
            SESSIONS, json={"provider": "codex", "title": "Login"}, headers=self.h()
        ).json()
        body = {"status": "done", **({"summary": summary} if summary else {})}
        res = self.client.post(
            f"{SESSIONS}/{opened['id']}/close", json=body, headers=self.h()
        )
        assert res.status_code == 200, res.text

        return res.json()

    def saved(self) -> list[dict]:
        return self.client.get(CONTEXT, headers=self.h()).json()["items"]

    def proposals(self) -> list[dict]:
        res = self.client.get(PROPOSALS, headers=self.h())
        assert res.status_code == 200, res.text

        return res.json()["items"]

    def test_a_summary_is_proposed_not_saved(self):
        closed = self.close()

        (proposed,) = self.proposals()
        self.assertEqual(proposed["id"], closed["proposal_id"])
        self.assertEqual(proposed["state"], "proposed")
        self.assertEqual(proposed["session_id"], closed["id"])
        self.assertEqual(proposed["title"], "Agent session: Login")
        self.assertEqual(self.saved(), [])
        self.assertEqual(
            self.client.get(
                f"{CONTEXT}/{proposed['id']}", headers=self.h()
            ).status_code,
            404,
        )

    def test_a_close_without_summary_proposes_nothing(self):
        closed = self.close(None)

        self.assertIsNone(closed["proposal_id"])
        self.assertEqual(self.proposals(), [])

    def test_a_save_with_edits_puts_it_in_the_context(self):
        proposal = self.close()["proposal_id"]

        res = self.client.post(
            f"{PROPOSALS}/{proposal}/save",
            json={"title": "Login: use v2", "tags": ["api"]},
            headers=self.h(),
        )

        self.assertEqual(res.status_code, 200, res.text)
        self.assertEqual(res.json()["state"], "saved")
        (entry,) = self.saved()
        self.assertEqual(entry["title"], "Login: use v2")
        self.assertEqual(entry["body"], "Use the v2 endpoint; v1 times out.")
        self.assertEqual(entry["tags"], ["api"])
        self.assertEqual(self.proposals(), [])

    def test_a_discard_never_reaches_the_context(self):
        proposal = self.close()["proposal_id"]

        gone = self.client.delete(f"{PROPOSALS}/{proposal}", headers=self.h())
        again = self.client.post(
            f"{PROPOSALS}/{proposal}/save", json={}, headers=self.h()
        )

        self.assertEqual(gone.status_code, 204)
        self.assertEqual(again.status_code, 404)
        self.assertEqual(self.saved(), [])

    def test_a_saved_entry_is_not_a_proposal(self):
        made = self.client.post(
            CONTEXT, json={"title": "Kept", "body": "x"}, headers=self.h()
        ).json()

        res = self.client.post(
            f"{PROPOSALS}/{made['id']}/save", json={}, headers=self.h()
        )

        self.assertEqual(res.status_code, 404)

    def test_a_viewer_reads_proposals_but_does_not_save_them(self):
        proposal = self.close()["proposal_id"]
        self.as_role("viewer")

        listed = self.client.get(PROPOSALS, headers=self.h())
        saved = self.client.post(
            f"{PROPOSALS}/{proposal}/save", json={}, headers=self.h()
        )
        dropped = self.client.delete(f"{PROPOSALS}/{proposal}", headers=self.h())

        self.assertEqual(listed.status_code, 200)
        self.assertFalse(listed.json()["can_write"])
        self.assertEqual(saved.status_code, 403)
        self.assertEqual(dropped.status_code, 403)

    def test_the_context_prompt_leaves_proposals_out(self):
        self.close("SECRET-PROPOSAL")

        prompt = self.client.get(
            "/api/v1/projects/p1/apps/a1/context-prompt",
            headers={**self.h(), "Accept": "text/markdown"},
        )

        self.assertNotIn("SECRET-PROPOSAL", prompt.text)
