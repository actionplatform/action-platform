"""`action-platform agent-sessions hook start|stop` and `flush`: a session is always kept, on the repository's app under any profile, on the organization, or spooled until the platform answers."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from typer.testing import CliRunner

from action_platform.cli import agent_spool
from action_platform.cli.commands import agent_hook
from action_platform.cli.setup import app
from action_platform.remote.client import Remote
from action_platform.remote.schemas import ProjectRow

BASE = "projects/p1/apps/a1/agent-sessions"
SESSION = {
    "id": "s1",
    "provider": "claude-code",
    "title": "t",
    "status": "running",
    "created_at": "2026-12-01T10:00:00Z",
    "updated_at": "2026-12-01T10:00:00Z",
}
PROJECT = ProjectRow.model_validate(
    {
        "id": "p1",
        "name": "Web",
        "slug": "web",
        "organization": {"id": "o1", "name": "Acme"},
        "apps": [{"id": "a1", "registry_id": "r1", "name": "demo"}],
    }
)


class HookCase(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.sent: list[tuple] = []
        self.down = False
        self.logins: dict[str | None, Remote] = {}
        self.cwd = self.tmp / "repo"
        self.cwd.mkdir()

        for patch in (
            mock.patch.object(agent_hook, "STATE", self.tmp / "state"),
            mock.patch.object(agent_spool, "SPOOL", self.tmp / "state" / "spool"),
            mock.patch.object(agent_spool, "FRESH_SECONDS", 0),
            mock.patch.object(agent_hook, "_branch", return_value="feature/2311-auto"),
            mock.patch.object(
                agent_hook, "_repository", return_value="https://git.example/r.git"
            ),
            mock.patch.object(
                agent_spool, "remotes", side_effect=lambda: list(self.logins.items())
            ),
            mock.patch.object(
                agent_spool, "remote_of", side_effect=lambda p: self.logins.get(p)
            ),
            mock.patch.dict("os.environ", {"AP_NO_AGENT_HOOKS": ""}),
        ):
            patch.start()
            self.addCleanup(patch.stop)

    def login(self, profile: str | None, projects: list[ProjectRow]) -> Remote:
        remote = Remote(f"https://{profile or 'default'}.example", "t")

        def call(method, path, body=None, organization=None, **query):
            if self.down:
                raise OSError("network is down")

            self.sent.append((profile, method, path, body, organization))

            return {**SESSION, **(body or {})}

        for patch in (
            mock.patch.object(remote, "_call", side_effect=call),
            mock.patch.object(remote, "projects", return_value=projects),
        ):
            patch.start()
            self.addCleanup(patch.stop)

        self.logins[profile] = remote

        return remote

    def declare_app(self) -> None:
        (self.cwd / "platform.toml").write_text(
            '[project]\nname = "demo"\n', encoding="utf-8"
        )

    def hook(self, verb: str, payload: dict | None = None, *args: str) -> None:
        result = CliRunner().invoke(
            app,
            ["agent-sessions", "hook", verb, *args],
            input=json.dumps(
                {"session_id": "abc", "cwd": str(self.cwd), "model": "opus"}
                if payload is None
                else payload
            ),
        )
        self.assertEqual(result.exit_code, 0, result.output)

    def spooled(self) -> list[dict]:
        folder = agent_spool.SPOOL

        if not folder.is_dir():
            return []

        return [
            json.loads(f.read_text(encoding="utf-8"))
            for f in sorted(folder.glob("*.json"))
        ]


class AppSessionTest(HookCase):
    def test_start_opens_on_the_app_and_stop_closes_it(self):
        self.declare_app()
        self.login(None, [PROJECT])

        self.hook("start")
        self.hook("stop")

        opened, closed = self.sent
        self.assertEqual(opened[2], BASE)
        self.assertEqual(opened[3]["title"], "#2311 feature/2311-auto")
        self.assertEqual(opened[3]["repository"], "https://git.example/r.git")
        self.assertIn("started_at", opened[3])
        self.assertEqual(opened[4], "o1")
        self.assertEqual(closed[2], f"{BASE}/s1/close")
        self.assertEqual(closed[3]["status"], "done")
        self.assertIn("closed_at", closed[3])
        self.assertEqual(self.spooled(), [])

    def test_the_first_profile_that_has_the_app_wins(self):
        self.declare_app()
        self.login(None, [])
        self.login("stackin", [PROJECT])

        self.hook("start")
        self.hook("stop")

        self.assertEqual([s[0] for s in self.sent], ["stackin", "stackin"])
        self.assertEqual(self.sent[0][2], BASE)

    def test_stop_closes_the_session_after_its_directory_is_gone(self):
        self.declare_app()
        self.login(None, [PROJECT])

        self.hook("start")
        (self.cwd / "platform.toml").unlink()
        self.cwd.rmdir()
        self.hook("stop")

        self.assertEqual(self.sent[-1][2], f"{BASE}/s1/close")

    def test_a_second_start_of_the_same_run_opens_nothing(self):
        self.declare_app()
        self.login(None, [PROJECT])

        self.hook("start")
        self.hook("start")

        self.assertEqual(len(self.sent), 1)


class OrganizationSessionTest(HookCase):
    def test_a_directory_that_is_no_app_opens_on_the_organization(self):
        self.login(None, [PROJECT])

        self.hook("start")
        self.hook("stop")

        self.assertEqual(
            [s[2] for s in self.sent],
            ["agent-sessions", "agent-sessions/s1/close"],
        )
        self.assertEqual(self.sent[0][3]["title"], "#2311 feature/2311-auto")

    def test_an_app_no_profile_has_goes_to_the_default_organization(self):
        self.declare_app()
        self.login(None, [])
        self.login("other", [])

        self.hook("start")

        self.assertEqual(self.sent[0][:3], (None, "POST", "agent-sessions"))


class SpoolTest(HookCase):
    def test_without_a_login_the_session_is_spooled_and_sent_later(self):
        self.hook("start")
        self.hook("stop", None, "--status", "cancelled")

        kept = self.spooled()
        self.assertEqual(len(kept), 1)
        self.assertEqual(kept[0]["status"], "cancelled")
        self.assertEqual(kept[0]["repository"], "https://git.example/r.git")
        started = kept[0]["started_at"]
        ended = kept[0]["closed_at"]

        self.login(None, [])
        result = CliRunner().invoke(app, ["agent-sessions", "hook", "flush"])

        self.assertEqual(result.exit_code, 0, result.output)
        opened, closed = self.sent
        self.assertEqual(opened[3]["started_at"], started)
        self.assertEqual(closed[3], {"status": "cancelled", "closed_at": ended})
        self.assertEqual(self.spooled(), [])

    def test_a_platform_that_is_down_spools_and_the_next_hook_replays(self):
        self.login(None, [])
        self.down = True

        self.hook("start")
        self.assertEqual(len(self.spooled()), 1)

        self.down = False
        self.hook("start", {"session_id": "next", "cwd": str(self.cwd)})

        self.assertEqual(
            [s[2] for s in self.sent], ["agent-sessions", "agent-sessions"]
        )
        self.assertEqual(self.spooled(), [])

        self.hook("stop")
        self.assertEqual(self.sent[-1][2], "agent-sessions/s1/close")

    def test_a_close_that_fails_is_spooled_and_replayed(self):
        self.login(None, [])
        self.hook("start")
        self.down = True
        self.hook("stop")

        kept = self.spooled()
        self.assertEqual(kept[0]["place"]["session"], "s1")

        self.down = False
        self.hook("start", {"session_id": "later", "cwd": str(self.cwd)})

        self.assertIn("agent-sessions/s1/close", [s[2] for s in self.sent])

    def test_opt_out_records_nothing(self):
        self.login(None, [])

        with mock.patch.dict("os.environ", {"AP_NO_AGENT_HOOKS": "1"}):
            self.hook("start")

        self.assertEqual(self.sent, [])
        self.assertEqual(self.spooled(), [])

    def test_an_empty_payload_does_nothing(self):
        self.login(None, [])
        self.hook("start", {})

        self.assertEqual(self.sent, [])
        self.assertEqual(self.spooled(), [])


class ProfilesTest(unittest.TestCase):
    def test_every_profile_with_credentials_is_listed_once(self):
        root = Path(tempfile.mkdtemp())

        for name in ("stackin", "beta"):
            (root / name).mkdir()
            (root / name / "credentials.json").write_text("{}", encoding="utf-8")

        (root / "plugins").mkdir()
        (root / "empty").mkdir()

        with mock.patch.object(agent_spool, "home", return_value=root):
            self.assertEqual(agent_spool.profiles(), [None, "", "beta", "stackin"])
