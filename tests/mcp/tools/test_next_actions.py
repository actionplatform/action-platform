import asyncio
import subprocess
import unittest
from datetime import datetime, timedelta, timezone
from typing import Any

from action_platform.core.exception import ActionPlatformError
from tests.mcp.support import HAS_MCP, McpCase
from tests.mcp.tools.test_remote import FakeRemote

if HAS_MCP:
    from action_platform.mcp import catalog
    from action_platform.mcp.server import MCPServer
    from action_platform.mcp.tools import remote as remote_tools

NOW = datetime.now(timezone.utc)
WRITES = {"start_branch", "release", "deploy", "open_pr", "merge_pr"}


def iso(delta: timedelta) -> str:
    return (NOW + delta).isoformat()


def release(tag: str = "v1.2.0", age: timedelta = timedelta(days=-1)) -> dict:
    return {
        "tag": tag,
        "version": tag.removeprefix("v"),
        "date": iso(age),
        "latest": True,
    }


def pull(
    number: int, state: str, head: str, merged_ago: timedelta | None = None
) -> dict:
    return {
        "id": f"pr{number}",
        "number": number,
        "title": f"change {number}",
        "url": f"https://x/pr/{number}",
        "head": head,
        "base": "main",
        "state": state,
        "draft": False,
        "created_at": iso(timedelta(days=-3)),
        "updated_at": iso(timedelta(days=-1)),
        "merged_at": iso(merged_ago) if merged_ago is not None else None,
        "source": "github",
    }


def approval(title: str) -> dict:
    return {
        "id": "r1",
        "kind": "deploy",
        "action": "deployments_create",
        "title": title,
        "status": "pending",
        "project": None,
        "team": None,
        "app": {"id": "d1"},
        "scope": "prod",
        "criticality": "high",
        "version": "1.2.0",
        "requested_by": None,
        "requested_via": None,
        "agent": False,
        "created_at": iso(timedelta(hours=-1)),
        "opened_at": None,
        "expires_at": iso(timedelta(days=1)),
        "decided_at": None,
        "emailed_at": None,
        "reason": None,
        "required": 1,
        "approvals": 0,
        "escalated": False,
        "approvers": [],
        "decisions": [],
        "policy": {},
        "snapshot": {},
        "can_decide": False,
        "why_not": None,
    }


def summary(version: str | None) -> list[dict]:
    return [
        {
            "target": "web",
            "stage": "prod",
            "id": "d1",
            "version": version or "",
            "status": "succeeded",
            "executor": "ci",
            "live_version": version,
        }
    ]


def freeze(**over: Any) -> dict:
    return {
        "id": "f1",
        "name": "holiday",
        "starts_at": (NOW - timedelta(hours=1)).replace(tzinfo=None).isoformat(),
        "ends_at": (NOW + timedelta(hours=1)).replace(tzinfo=None).isoformat(),
        "repeat": "none",
        "criticalities": ["high"],
        "app_ids": [],
        "project_id": None,
        "enabled": True,
        "can_edit": False,
        "created_at": iso(timedelta(days=-9)),
        "updated_at": iso(timedelta(days=-9)),
        **over,
    }


class Scenario(FakeRemote):
    def __init__(self, **state: Any) -> None:
        super().__init__()
        self.state = state
        self.projects_rows = [
            {
                "id": "p1",
                "name": "Shop",
                "slug": "shop",
                "apps": [{"id": "d1", "registry_id": "a1", "name": "orders"}],
            }
        ]

    def answer(self, name: str) -> Any:
        state = self.state

        if name == "app":
            return {
                "id": "d1",
                "url": "https://x/orders",
                "default_branch": "main",
                "branch": state.get("branch", "main"),
                "clean": state.get("clean", True),
            }

        if name == "pull_requests":
            items = state.get("pulls", [])

            return {"items": items, "total": len(items), "page": 1, "per": 20}

        if name == "releases":
            return state.get("releases", [])

        if name == "deployments":
            return {
                "targets": [],
                "summary": state.get("summary", []),
                "deployments": [],
            }

        if name == "readiness":
            return state.get("readiness", [])

        if name == "freezes":
            items = state.get("freezes", [])

            return {
                "timezone": "UTC",
                "items": items,
                "can_create_organization": False,
                "manageable_projects": [],
            }

        if name == "approvals":
            return {
                "items": state.get("approvals", []),
                "counts": {"to_decide": 0, "pending": 0, "history": 0},
            }

        return super().answer(name)


@unittest.skipUnless(HAS_MCP, "mcp is not installed")
class NextActionsTest(McpCase):
    def ask(self, **state: Any) -> tuple[dict, Scenario]:
        fake = Scenario(**state)
        mcp = MCPServer("action-platform")
        remote_tools.register(mcp, fake)
        result = asyncio.run(mcp.call_tool("next_actions", {"id": "a1"}))

        return result.structured_content, fake

    def stage(self, **state: Any) -> str:
        return self.ask(**state)[0]["stage"]

    def test_no_branch(self):
        self.assertEqual(self.stage(), "no_branch")

    def test_a_branch_with_changes(self):
        self.assertEqual(
            self.stage(branch="feature/1-login", clean=False), "branch_with_changes"
        )

    def test_a_pull_request_that_is_open(self):
        self.assertEqual(
            self.stage(
                branch="feature/1-login",
                pulls=[pull(7, "open", "feature/1-login")],
            ),
            "pull_request_open",
        )

    def test_a_pull_request_that_was_merged_after_the_last_release(self):
        self.assertEqual(
            self.stage(
                releases=[release(age=timedelta(days=-2))],
                summary=summary("v1.2.0"),
                pulls=[pull(8, "merged", "feature/2", timedelta(hours=-3))],
            ),
            "pull_request_merged",
        )

    def test_a_release_cut_and_not_deployed(self):
        answer, _ = self.ask(releases=[release()], summary=summary("v1.1.0"))

        self.assertEqual(answer["stage"], "release_cut")
        self.assertIn("releases_readiness", [a["tool"] for a in answer["actions"]])
        self.assertIn("deployments_create", [a["tool"] for a in answer["actions"]])

    def test_a_release_that_is_blocked(self):
        self.assertEqual(
            self.stage(
                releases=[release()],
                summary=summary("v1.1.0"),
                readiness=[{"stage": "prod", "status": "done", "verdict": "blocked"}],
            ),
            "readiness_blocked",
        )

    def test_a_freeze_that_holds_the_deploy(self):
        self.assertEqual(
            self.stage(
                releases=[release()], summary=summary("v1.1.0"), freezes=[freeze()]
            ),
            "frozen",
        )

    def test_a_weekly_freeze_holds_in_a_later_week(self):
        started = (NOW - timedelta(weeks=3, hours=1)).replace(tzinfo=None)
        later = freeze(
            repeat="weekly",
            starts_at=started.isoformat(),
            ends_at=(started + timedelta(hours=2)).isoformat(),
        )

        self.assertEqual(
            self.stage(
                releases=[release()], summary=summary("v1.1.0"), freezes=[later]
            ),
            "frozen",
        )

    def test_a_freeze_that_is_off_or_over_holds_nothing(self):
        over = freeze(
            ends_at=(NOW - timedelta(minutes=5)).replace(tzinfo=None).isoformat()
        )

        for ignored in (freeze(enabled=False), over):
            self.assertEqual(
                self.stage(
                    releases=[release()],
                    summary=summary("v1.1.0"),
                    freezes=[ignored],
                ),
                "release_cut",
            )

    def test_an_approval_request_that_waits(self):
        waiting = approval("Deploy 1.2.0 to prod")
        found = self.ask(
            releases=[release()],
            summary=summary("v1.1.0"),
            freezes=[freeze()],
            approvals=[waiting],
        )[0]

        self.assertEqual(found["stage"], "waiting_approval")
        self.assertEqual(found["also"], ["frozen", "release_cut"])
        self.assertEqual(found["facts"]["waiting_approvals"], ["Deploy 1.2.0 to prod"])

    def test_a_release_that_is_deployed(self):
        self.assertEqual(
            self.stage(releases=[release()], summary=summary("v1.2.0")), "deployed"
        )

    def test_it_never_writes(self):
        found, fake = self.ask(releases=[release()], summary=summary("v1.1.0"))
        called = {name for name, _, _ in fake.calls}

        self.assertFalse(called & WRITES)

        mcp = MCPServer("action-platform")
        remote_tools.register(mcp, fake)
        tools = {t.name: t for t in asyncio.run(mcp.list_tools())}

        self.assertTrue(tools["next_actions"].annotations.read_only_hint)

    def test_a_fact_that_cannot_be_read_is_named_and_left_out(self):
        class Refused(Scenario):
            def freezes(self, *args, **kwargs):
                raise ActionPlatformError("403: forbidden")

        fake = Refused(releases=[release()], summary=summary("v1.1.0"))
        mcp = MCPServer("action-platform")
        remote_tools.register(mcp, fake)
        result = asyncio.run(mcp.call_tool("next_actions", {"id": "a1"}))

        self.assertEqual(result.structured_content["unknown"], ["freezes"])
        self.assertEqual(result.structured_content["stage"], "release_cut")

    def test_the_actions_name_tools_the_server_serves(self):
        found, fake = self.ask(releases=[release()], summary=summary("v1.1.0"))
        mcp = MCPServer("action-platform")
        remote_tools.register(mcp, fake)
        served = {t.name for t in catalog.registered(mcp)}

        for action in found["actions"]:
            self.assertIn(action["tool"], served)
            self.assertTrue(action["reason"])

    def git(self, *args: str) -> None:
        subprocess.run(["git", *args], cwd=self.work, check=True, capture_output=True)

    def test_the_local_variant_reads_git_only(self):
        self.work = self.tmp_path / "checkout"
        self.work.mkdir()
        self.git("init", "-b", "main")
        self.git("config", "user.email", "a@b.c")
        self.git("config", "user.name", "a")
        (self.work / "a.txt").write_text("a", encoding="utf-8")
        self.git("add", "a.txt")
        self.git("commit", "-m", "chore: first")

        on_main = self.call("next_actions", project=str(self.work))

        self.git("checkout", "-b", "feature/1-login")
        (self.work / "b.txt").write_text("b", encoding="utf-8")

        changed = self.call("next_actions", project=str(self.work))

        self.assertEqual(on_main["stage"], "no_branch")
        self.assertIn("pull_requests", on_main["unknown"])
        self.assertEqual(changed["stage"], "branch_with_changes")

    def test_the_local_variant_refuses_what_is_not_a_checkout(self):
        with self.assertRaises(Exception) as caught:
            self.call("next_actions", project=str(self.tmp_path))

        self.assertIn("not a git checkout", str(caught.exception))


if __name__ == "__main__":
    unittest.main()
