"""action_platform.remote.client — the device-flow login and the HTTP client, without network."""

from __future__ import annotations

import json
import unittest

from pydantic import ValidationError

from action_platform.core.exception import ActionPlatformError
from action_platform.remote import client, credentials, schemas
from tests.core.test_destination import Server
from tests.support import TempCase

DEVICE_CODE = {
    "device_code": "dc",
    "user_code": "ABCD-EFGH",
    "verification_uri": "/device",
    "interval": 0,
    "expires_in": 60,
}


class LoginCase(TempCase):
    def setUp(self):
        super().setUp()
        self.setenv("AP_HOME", str(self.tmp_path))
        self.delenv("AP_SERVER")
        self.delenv("AP_TOKEN")
        self.calls: list[tuple[str, str]] = []
        self.patch(client.time, "sleep", lambda s: None)
        self.opened: list[str] = []
        self.patch(client.webbrowser, "open", lambda u: self.opened.append(u))

    def answers(self, *replies) -> None:
        it = iter([DEVICE_CODE, *replies])

        def fake_request(
            method,
            url,
            body=None,
            token=None,
            timeout=60,
            client=None,
            organization=None,
            prefer=None,
        ):
            self.calls.append((method, url))
            answer = next(it)
            if isinstance(answer, Exception):
                raise answer
            return answer

        self.patch(client, "_request", fake_request)


class LoginTest(LoginCase):
    def test_polls_until_approved_and_survives_a_network_blip(self):
        self.answers(
            client.RemoteError(
                400, "Authorization pending", code="authorization_pending"
            ),
            client.RemoteError(400, "slow_down"),
            ActionPlatformError("cannot reach https://p.example: timed out"),
            {
                "access_token": "session-token",
                "token_type": "Bearer",
                "scope": "read write",
            },
            {"token": "jwt-token", "scope": ["read", "write"]},
        )
        shown: list[str] = []

        creds = client.login(
            "https://p.example/", echo=shown.append, scope="read,write"
        )

        self.assertEqual(
            creds,
            credentials.Credentials("https://p.example", "jwt-token", "read write"),
        )
        self.assertEqual(credentials.load(), creds)
        self.assertEqual(self.opened, ["https://p.example/device"])
        self.assertTrue(any("ABCD-EFGH" in line for line in shown))
        self.assertEqual(
            self.calls[0], ("POST", "https://p.example/api/auth/device/code")
        )
        self.assertEqual(self.calls[-1], ("POST", "https://p.example/api/auth/tokens"))
        self.assertEqual(len(self.calls), 6)

    def test_opens_the_plain_device_page_without_the_code(self):
        complete = {
            **DEVICE_CODE,
            "verification_uri_complete": "/device?user_code=ABCD-EFGH",
        }
        replies = iter(
            [
                complete,
                {"access_token": "session-token", "token_type": "Bearer"},
                {"token": "jwt-token", "scope": ["read"]},
            ]
        )
        self.patch(client, "_request", lambda *a, **k: next(replies))
        shown: list[str] = []

        client.login("https://p.example", echo=shown.append, scope="read")

        self.assertEqual(self.opened, ["https://p.example/device"])
        self.assertFalse(any("user_code=" in line for line in shown))

    def test_scope_is_validated_before_anything_is_sent(self):
        self.answers()

        with self.assertRaisesRegex(ActionPlatformError, "unknown scope"):
            client.login("https://p.example", echo=lambda s: None, scope="read,root")

        self.assertEqual(self.calls, [])
        self.assertEqual(client.parse_scope("write"), ["read", "write"])
        self.assertEqual(
            client.parse_scope("admin, read release"), ["read", "release", "admin"]
        )

    def test_denied_expired_and_unknown_errors(self):
        self.answers(client.RemoteError(400, "access_denied"))
        with self.assertRaisesRegex(ActionPlatformError, "denied"):
            client.login("https://p.example", echo=lambda s: None)

        self.answers(client.RemoteError(400, "expired_token"))
        with self.assertRaisesRegex(ActionPlatformError, "expired"):
            client.login("https://p.example", echo=lambda s: None)

        self.answers(client.RemoteError(400, "request pending review"))
        with self.assertRaises(client.RemoteError):
            client.login("https://p.example", echo=lambda s: None)

    def test_reads_the_oauth_error_code_from_the_body(self):
        import io
        import urllib.error

        body = json.dumps(
            {
                "error": "authorization_pending",
                "error_description": "Authorization pending",
            }
        ).encode()
        err = urllib.error.HTTPError("u", 400, "Bad Request", {}, io.BytesIO(body))
        self.patch(
            client.destination,
            "urlopen",
            lambda *a, **k: (_ for _ in ()).throw(err),
        )

        with self.assertRaises(client.RemoteError) as caught:
            client._request("POST", "https://p.example/x", {})

        self.assertEqual(caught.exception.code, "authorization_pending")
        self.assertEqual(caught.exception.detail, "Authorization pending")

    def test_reads_the_code_the_api_sends_with_its_detail(self):
        import io
        import urllib.error

        body = json.dumps(
            {
                "detail": {
                    "code": "readiness_pending",
                    "detail": "v1.2.3 has no passing readiness check for prod yet",
                }
            }
        ).encode()
        err = urllib.error.HTTPError("u", 409, "Conflict", {}, io.BytesIO(body))
        self.patch(
            client.destination,
            "urlopen",
            lambda *a, **k: (_ for _ in ()).throw(err),
        )

        with self.assertRaises(client.RemoteError) as caught:
            client._request("POST", "https://p.example/x", {})

        self.assertEqual(caught.exception.code, "readiness_pending")
        self.assertEqual(
            caught.exception.detail,
            "v1.2.3 has no passing readiness check for prod yet",
        )
        self.assertIsNone(caught.exception.next_step)

    def test_reads_the_next_step_the_api_sends_with_its_code(self):
        import io
        import urllib.error

        body = json.dumps(
            {
                "detail": {
                    "code": "already_released",
                    "detail": "develop is already released at this commit as v1.3.0-rc.1: nothing new to release. Next: promote",
                    "next_step": "promote",
                }
            }
        ).encode()
        err = urllib.error.HTTPError("u", 409, "Conflict", {}, io.BytesIO(body))
        self.patch(
            client.destination,
            "urlopen",
            lambda *a, **k: (_ for _ in ()).throw(err),
        )

        with self.assertRaises(client.RemoteError) as caught:
            client._request("POST", "https://p.example/x", {})

        self.assertEqual(caught.exception.code, "already_released")
        self.assertEqual(caught.exception.next_step, "promote")
        self.assertTrue(str(caught.exception).endswith("Next: promote"))

    @staticmethod
    def raising(error):
        def urlopen(*args, **kwargs):
            raise error

        return urlopen

    def test_a_rate_limit_keeps_the_seconds_to_wait(self):
        import io
        import urllib.error

        for headers, payload in (
            ({}, {"detail": "rate limited", "retry_after": 17}),
            ({"retry-after": "9"}, {"detail": "rate limited"}),
        ):
            with self.subTest(headers=headers):
                err = urllib.error.HTTPError(
                    "u",
                    429,
                    "Too Many Requests",
                    headers,
                    io.BytesIO(json.dumps(payload).encode()),
                )
                self.patch(client.destination, "urlopen", self.raising(err))

                with self.assertRaises(client.RemoteError) as caught:
                    client._request("POST", "https://p.example/x", {})

                self.assertEqual(
                    caught.exception.retry_after, payload.get("retry_after", 9)
                )

    def test_a_failure_while_reading_the_answer_names_the_url(self):
        import http.client

        for raised in (
            TimeoutError(),
            ConnectionResetError(),
            http.client.RemoteDisconnected(),
        ):
            with self.subTest(raised=type(raised).__name__):
                self.patch(
                    client.destination,
                    "urlopen",
                    lambda *a, e=raised, **k: (_ for _ in ()).throw(e),
                )

                with self.assertRaises(ActionPlatformError) as caught:
                    client._request("POST", "https://p.example/x", {})

                self.assertIn("https://p.example/x", str(caught.exception))
                self.assertIn(type(raised).__name__, str(caught.exception))

    def test_gives_up_after_repeated_network_failures(self):
        self.answers(*[ActionPlatformError("cannot reach") for _ in range(7)])

        with self.assertRaisesRegex(ActionPlatformError, "giving up"):
            client.login("https://p.example", echo=lambda s: None)


LISTED = ("apps", "projects", "teams", "members", "commits")
ANSWER = {
    "ok": True,
    "id": "p1",
    "name": "Shop",
    "slug": "shop",
    "registry_id": "r1",
    "current": "1.0.0",
    "next": "1.1.0",
    "changelog": "",
    "dry_run": False,
}


class RemoteClientTest(TempCase):
    def setUp(self):
        super().setUp()
        self.setenv("AP_HOME", str(self.tmp_path))
        self.delenv("AP_SERVER")
        self.delenv("AP_TOKEN")
        self.seen: dict = {}
        self.rows: list = []
        self.answer: object = ANSWER

        def fake_request(
            method,
            url,
            body=None,
            token=None,
            timeout=60,
            client=None,
            organization=None,
        ):
            self.seen.update(
                method=method,
                url=url,
                body=body,
                token=token,
                timeout=timeout,
                client=client,
                organization=organization,
            )
            path = url.split("?")[0]

            if method == "GET" and path.endswith(LISTED):
                return self.rows

            return self.answer

        self.patch(client, "_request", fake_request)

    def test_generating_an_app_waits_longer_than_other_calls(self):
        remote = client.Remote("https://p.example", "tok")
        self.answer = {
            "id": "a1",
            "registry_id": "r1",
            "name": "orders",
            "pushed": True,
        }

        remote.init("p1", {"type": "web", "name": "Orders"})
        self.assertEqual(self.seen["timeout"], client.INIT_SECONDS)

        remote.remove_app("p1", "d1")
        self.assertEqual(self.seen["timeout"], client.REQUEST_SECONDS)

    def test_a_delete_answered_without_a_body_is_an_empty_removal(self):
        remote = client.Remote("https://p.example", "tok")
        self.answer = None

        self.assertEqual(remote.remove_app("p1", "d1").removed, [])
        self.assertEqual(remote.delete_project("p1").repositories, [])

    def test_one_app_moves_on_its_own_path_and_several_in_bulk(self):
        remote = client.Remote("https://p.example", "tok")
        self.answer = {
            "dry_run": True,
            "project": {"id": "p2", "name": "Ops", "slug": "ops"},
            "apps": [],
        }

        remote.move_apps(["a1"], "ops")
        self.assertEqual(self.seen["method"], "POST")
        self.assertTrue(self.seen["url"].endswith("/api/v1/apps/a1/move"))
        self.assertEqual(self.seen["body"], {"project": "ops", "dry_run": True})

        remote.move_apps(["a1", "a2"], "ops", False)
        self.assertTrue(self.seen["url"].endswith("/api/v1/apps/move"))
        self.assertEqual(
            self.seen["body"],
            {"apps": ["a1", "a2"], "project": "ops", "dry_run": False},
        )

    def test_the_removal_preview_reads_what_is_lost(self):
        remote = client.Remote("https://p.example", "tok")
        self.answer = {
            "id": "d1",
            "registry_id": "a1",
            "name": "orders",
            "lost": ["2 scopes"],
        }

        found = remote.removal("p1", "d1")

        self.assertEqual(self.seen["method"], "GET")
        self.assertTrue(self.seen["url"].endswith("/projects/p1/apps/d1/removal"))
        self.assertEqual(found.lost, ["2 scopes"])

    def test_deleting_a_scope_answers_with_the_scopes_left(self):
        remote = client.Remote("https://p.example", "tok")
        self.answer = {"items": [], "kinds": [], "criticalities": []}

        remote.delete_scope("p1", "a1", "dev")

        self.assertEqual(self.seen["method"], "GET")
        self.assertTrue(self.seen["url"].endswith("/projects/p1/apps/a1/scopes"))

    def test_a_background_deploy_answers_with_its_job(self):
        remote = client.Remote("https://p.example", "tok")
        self.answer = {"job": "j1", "poll": "/api/v1/jobs/j1", "status": "queued"}

        queued = remote.deploy_later("a1", "prod", "1.2.3")

        self.assertEqual(queued.job, "j1")
        self.assertEqual(
            self.seen["body"], {"stage": "prod", "dry_run": False, "version": "1.2.3"}
        )

    def test_a_hotfix_during_a_freeze_sends_its_reason(self):
        remote = client.Remote("https://p.example", "tok")
        self.answer = {
            "job": "j1",
            "poll": "/api/v1/jobs/j1",
            "status": "queued",
            "approval": "r1",
            "message": "waiting for approval: r1",
        }

        queued = remote.deploy("a1", "prod", False, "1.2.4", reason="checkout is down")

        self.assertEqual(queued.approval, "r1")
        self.assertEqual(
            self.seen["body"],
            {
                "stage": "prod",
                "dry_run": False,
                "version": "1.2.4",
                "reason": "checkout is down",
            },
        )

    def test_a_preflight_answers_inline(self):
        self.answer = [{"target": "api", "ok": True, "version": "1.2.3"}]

        (result,) = client.Remote("https://p.example", "tok").deploy("a1", "prod")

        self.assertEqual((result.target, result.ok), ("api", True))
        self.assertEqual(
            self.seen["body"], {"stage": "prod", "dry_run": True, "version": None}
        )

    def followed(self, *jobs: object) -> list[tuple[str, str]]:
        """Answer the queued call with job j1, then each GET of it with the next of `jobs`; the calls made, in order."""
        calls: list[tuple[str, str]] = []
        states = list(jobs)

        def fake_request(method, url, body=None, token=None, **_):
            calls.append((method, url.removeprefix("https://p.example/api/v1/")))

            if method == "POST":
                return {"job": "j1", "poll": "/api/v1/jobs/j1", "status": "queued"}

            state = states.pop(0)

            if isinstance(state, BaseException):
                raise state

            return {"id": "j1", "kind": "deploy", **state}

        self.patch(client, "_request", fake_request)
        self.patch(client.time, "sleep", lambda s: None)

        return calls

    def test_a_deploy_runs_as_a_job_and_is_followed_until_it_ends(self):
        calls = self.followed(
            {"status": "queued"},
            {"status": "running"},
            {
                "status": "done",
                "result": [
                    {
                        "target": "api",
                        "ok": True,
                        "version": "0.60.0-rc.1",
                        "stage": "dev",
                    }
                ],
            },
        )

        results = client.Remote("https://p.example", "tok").deploy(
            "a1", "dev", dry_run=False, version="0.60.0-rc.1"
        )

        self.assertEqual(
            [(r.target, r.ok, r.version) for r in results],
            [("api", True, "0.60.0-rc.1")],
        )
        self.assertEqual(
            calls,
            [
                ("POST", "projects/-/apps/a1/deploy"),
                ("GET", "jobs/j1"),
                ("GET", "jobs/j1"),
                ("GET", "jobs/j1"),
            ],
        )

    def test_a_failed_deploy_job_raises_its_error(self):
        self.followed({"status": "failed", "error": "jenkins said no"})

        with self.assertRaisesRegex(ActionPlatformError, "jenkins said no"):
            client.Remote("https://p.example", "tok").deploy(
                "a1", "dev", dry_run=False, version="1.0.0"
            )

    def test_a_poll_that_fails_is_retried(self):
        self.followed(
            client.RemoteError(502, "Bad Gateway"),
            TimeoutError("timed out"),
            {
                "status": "done",
                "result": [{"target": "api", "ok": True, "version": "1.0.0"}],
            },
        )

        (result,) = client.Remote("https://p.example", "tok").deploy(
            "a1", "dev", dry_run=False, version="1.0.0"
        )

        self.assertTrue(result.ok)

    def test_a_job_that_cannot_be_read_by_the_deadline_names_its_id(self):
        self.followed(client.RemoteError(401, "token expired"))

        with self.assertRaisesRegex(ActionPlatformError, "job j1 could not be read"):
            client.Remote("https://p.example", "tok").deploy(
                "a1", "dev", dry_run=False, version="1.0.0", wait=0
            )

    def test_a_deploy_still_running_after_the_wait_answers_with_its_job(self):
        self.followed({"status": "running"})

        queued = client.Remote("https://p.example", "tok").deploy(
            "a1", "dev", dry_run=False, version="1.0.0", wait=0
        )

        self.assertIsInstance(queued, schemas.JobQueued)
        self.assertEqual((queued.job, queued.status), ("j1", "running"))

    def test_a_release_runs_as_a_job_and_answers_its_preview(self):
        calls = self.followed({"status": "done", "result": ANSWER})

        preview = client.Remote("https://p.example", "tok").release(
            "a1", "minor", dry_run=False
        )

        self.assertEqual((preview.next, preview.dry_run), ("1.1.0", False))
        self.assertEqual(calls[0], ("POST", "projects/-/apps/a1/release"))

    def held(self) -> list[tuple[str, str]]:
        """Answer every call as the approval policy answers a call it holds."""
        calls: list[tuple[str, str]] = []

        def fake_request(method, url, body=None, token=None, **_):
            calls.append((method, url.removeprefix("https://p.example/api/v1/")))

            return {
                "job": "j1",
                "poll": "/api/v1/jobs/j1",
                "status": "queued",
                "approval": "r1",
                "message": "waiting for approval: r1",
            }

        self.patch(client, "_request", fake_request)

        return calls

    def test_a_held_release_or_merge_answers_at_once_with_its_request(self):
        calls = self.held()
        remote = client.Remote("https://p.example", "tok")

        for queued in (
            remote.release("a1", "minor", dry_run=False),
            remote.merge_pr("a1", 7, dry_run=False),
        ):
            self.assertIsInstance(queued, schemas.JobQueued)
            self.assertEqual(queued.message, "waiting for approval: r1")

        self.assertEqual(len(calls), 2)

    def test_a_merge_its_job_held_answers_with_the_request(self):
        plan = {
            "number": 7,
            "url": "https://x/pr/7",
            "head": "hotfix/7-x",
            "base": "main",
            "sha": "abc",
            "method": "merge",
            "problems": [],
            "ok": True,
            "dry_run": True,
            "merged": False,
            "merge_sha": None,
            "approval": "r1",
            "message": "waiting for approval: r1",
        }
        self.followed({"status": "done", "result": plan})

        answer = client.Remote("https://p.example", "tok").merge_pr(
            "a1", 7, dry_run=False
        )

        self.assertIsInstance(answer, schemas.ApprovalHeld)
        self.assertEqual(answer.approval, "r1")

    def test_a_held_team_or_settings_change_answers_with_its_request(self):
        self.held()
        remote = client.Remote("https://p.example", "tok")

        for answer in (
            remote.add_team_member("t1", "u1"),
            remote.set_team_member_role("t1", "u1", "deployer"),
            remote.assign_project_team("p1", "t1"),
            remote.remove_team_member("t1", "u1"),
            remote.create_scope("p1", "a1", {"name": "qa"}),
            remote.update_scope("p1", "a1", "qa", {"name": "qa"}),
            remote.delete_scope("p1", "a1", "qa"),
            remote.set_protection("p1", "a1", True),
        ):
            self.assertIsInstance(answer, schemas.ApprovalHeld)
            self.assertEqual(answer.approval, "r1")

    def test_a_merge_runs_as_a_job_and_answers_its_preview(self):
        merged = {
            "number": 7,
            "url": "https://x/pr/7",
            "head": "feature/7-x",
            "base": "develop",
            "sha": "abc",
            "method": "squash",
            "problems": [],
            "ok": True,
            "dry_run": False,
            "merged": True,
            "merge_sha": "m1",
        }
        calls = self.followed({"status": "done", "result": merged})

        preview = client.Remote("https://p.example", "tok").merge_pr(
            "a1", 7, dry_run=False
        )

        self.assertEqual((preview.merged, preview.merge_sha), (True, "m1"))
        self.assertEqual(
            calls, [("POST", "projects/-/apps/a1/merge"), ("GET", "jobs/j1")]
        )

    def test_sync_develop_runs_as_a_job_and_answers_the_back_merge(self):
        calls = self.followed(
            {
                "status": "done",
                "result": {"status": "waiting", "id": "b1", "pr_number": 20},
            }
        )

        opened = client.Remote("https://p.example", "tok").sync_develop(
            "a1", dry_run=False
        )

        self.assertEqual((opened.status, opened.pr_number), ("waiting", 20))
        self.assertEqual(
            calls, [("POST", "projects/-/apps/a1/sync-develop"), ("GET", "jobs/j1")]
        )

    def test_a_push_sends_the_bundle_as_base64_and_follows_the_job(self):
        pushed = {
            "branch": "bugfix/9-x",
            "created": False,
            "commits": ["fix: y"],
            "pull_request": None,
        }
        calls = self.followed({"status": "done", "result": pushed})
        sent: list = []
        original = client._request

        def spy(method, url, body=None, *args, **kwargs):
            sent.append(body)
            return original(method, url, body, *args, **kwargs)

        self.patch(client, "_request", spy)

        answer = client.Remote("https://p.example", "tok").push_branch(
            "a1", "bugfix/9-x", b"bundle-bytes", pull_request=True, body="b"
        )

        self.assertEqual(answer.commits, ["fix: y"])
        self.assertEqual(
            calls, [("POST", "projects/-/apps/a1/push"), ("GET", "jobs/j1")]
        )
        self.assertEqual(sent[0]["bundle"], "YnVuZGxlLWJ5dGVz")
        self.assertEqual((sent[0]["pull_request"], sent[0]["body"]), (True, "b"))

    def test_a_sync_runs_as_a_job_and_answers_the_entry(self):
        calls = self.followed(
            {
                "status": "done",
                "result": {
                    "id": "a1",
                    "name": "demo",
                    "url": "https://x/demo.git",
                    "path": "/w/a1",
                },
            }
        )

        entry = client.Remote("https://p.example", "tok").sync_app("a1")

        self.assertEqual(entry.id, "a1")
        self.assertEqual(
            calls, [("POST", "projects/-/apps/a1/sync"), ("GET", "jobs/j1")]
        )

    def test_a_reset_sync_sends_reset_in_the_body(self):
        self.followed(
            {
                "status": "done",
                "result": {"id": "a1", "name": "demo", "url": "u", "path": "/w/a1"},
            }
        )
        sent: list = []
        original = client._request

        def spy(method, url, body=None, *args, **kwargs):
            sent.append(body)

            return original(method, url, body, *args, **kwargs)

        self.patch(client, "_request", spy)

        client.Remote("https://p.example", "tok").sync_app("a1", reset=True)

        self.assertEqual(sent[0], {"reset": True})

    def test_calls_v1_with_bearer(self):
        remote = client.Remote("https://p.example", "tok")

        remote.release("p1", "minor")
        self.assertEqual(self.seen["method"], "POST")
        self.assertEqual(
            self.seen["url"], "https://p.example/api/v1/projects/-/apps/p1/release"
        )
        self.assertEqual(
            self.seen["body"],
            {"level": "minor", "dry_run": True, "branch": None, "component": None},
        )
        self.assertEqual(self.seen["token"], "tok")
        self.assertEqual(self.seen["client"], "action-platform-cli")

        remote.client = "claude-code/2.1"
        remote.apps()
        self.assertEqual(self.seen["client"], "claude-code/2.1")

        remote.commits("p1", limit=5)
        self.assertEqual(
            self.seen["url"],
            "https://p.example/api/v1/projects/-/apps/p1/commits?limit=5",
        )

        remote.write_manifest("p1", "[project]\n")
        self.assertEqual(self.seen["method"], "PUT")

        remote.export_manifest("p1")
        self.assertEqual(self.seen["method"], "POST")
        self.assertTrue(self.seen["url"].endswith("/apps/p1/manifest/export"))

    def test_a_ci_log_is_read_from_the_runs_log_route(self):
        remote = client.Remote("https://p.example", "tok")
        self.answer = {"text": "boom", "next_start": 4, "more": False}

        chunk = remote.ci_log("p1", "a1", 7, "app", 10, "build")

        self.assertEqual(chunk.text, "boom")
        self.assertEqual(self.seen["method"], "GET")
        self.assertEqual(
            self.seen["url"],
            "https://p.example/api/v1/projects/p1/apps/a1/ci/runs/7/log"
            "?job=app&start=10&node=build",
        )

    def test_a_failed_run_brief_is_read_from_the_runs_prompt_route(self):
        remote = client.Remote("https://p.example", "tok")
        self.answer = {"markdown": "# Fix it\n"}

        text = remote.ci_fix_prompt("p1", "a1", 7, "app")

        self.assertEqual(text, "# Fix it\n")
        self.assertEqual(
            self.seen["url"],
            "https://p.example/api/v1/projects/p1/apps/a1/ci/runs/7/prompt?job=app",
        )

    def test_the_checks_of_a_ref_are_read_from_the_checks_route(self):
        remote = client.Remote("https://p.example", "tok")
        self.answer = {"kind": "github_actions", "ref": "7", "checks": []}

        found = remote.ci_checks("p1", "a1", "7")

        self.assertEqual(found.kind, "github_actions")
        self.assertEqual(
            self.seen["url"],
            "https://p.example/api/v1/projects/p1/apps/a1/ci/checks?ref=7",
        )

    def test_one_ci_run_is_read_from_the_runs_route(self):
        remote = client.Remote("https://p.example", "tok")
        self.answer = {
            "run": {"job": "app", "number": 7, "status": "queued"},
            "job": {"name": "app", "kind": "ci", "label": "CI"},
            "waiting": "Waiting for next available executor",
        }

        found = remote.ci_run("p1", "a1", 7, "app")

        self.assertEqual(found.run.status, "queued")
        self.assertEqual(found.waiting, "Waiting for next available executor")
        self.assertEqual(
            self.seen["url"],
            "https://p.example/api/v1/projects/p1/apps/a1/ci/runs/7?job=app",
        )

    def test_an_apps_ci_queue_is_read_from_the_queue_route(self):
        remote = client.Remote("https://p.example", "tok")
        self.answer = {
            "id": "ci1",
            "name": "Jenkins",
            "kind": "jenkins",
            "queue": [{"why": "busy", "app": None}],
            "executors": [{"node": "built-in", "busy": False}],
        }

        found = remote.ci_queue("p1", "a1")

        self.assertEqual(found.queue[0].why, "busy")
        self.assertEqual(found.executors[0].node, "built-in")
        self.assertEqual(
            self.seen["url"], "https://p.example/api/v1/projects/p1/apps/a1/ci/queue"
        )

    def test_failed_ci_runs_are_listed_by_status(self):
        remote = client.Remote("https://p.example", "tok")
        self.answer = {"kind": "gitlab_ci", "jobs": [], "runs": []}

        remote.ci_pipelines("p1", "a1", None, "failure", 1)

        self.assertEqual(
            self.seen["url"],
            "https://p.example/api/v1/projects/p1/apps/a1/ci/runs"
            "?status=failure&limit=1",
        )

    def test_organization_level_calls_send_the_organization(self):
        remote = client.Remote("https://p.example", "tok")

        for call in (
            lambda: remote.projects(organization="acme"),
            lambda: remote.teams(organization="acme"),
            lambda: remote.members(organization="acme"),
            lambda: remote.create_project("Shop", "", organization="acme"),
            lambda: remote.create_team("Core", "", organization="acme"),
            lambda: remote.update_team("t1", "Core", "", organization="acme"),
            lambda: remote.delete_team("t1", organization="acme"),
            lambda: remote.add_team_member("t1", "u1", "viewer", organization="acme"),
            lambda: remote.set_team_member_role(
                "t1", "u1", "viewer", organization="acme"
            ),
            lambda: remote.assign_project_team("p1", None, organization="acme"),
            lambda: remote.set_member_role("u1", "member", organization="acme"),
            lambda: remote.add_app("p1", "https://x/y.git", None, "acme"),
            lambda: remote.remove_app("p1", "d1", True, "acme"),
            lambda: remote.delete_project("p1", False, "acme"),
        ):
            with self.subTest(call=call):
                call()
                self.assertEqual(self.seen["organization"], "acme")

        remote.remove_app("p1", "d1", True, "acme")
        self.assertEqual(
            self.seen["url"],
            "https://p.example/api/v1/projects/p1/apps/d1?repository=true",
        )
        self.assertIsNone(self.seen["body"])

        remote.projects()
        self.assertIsNone(self.seen["organization"])

    def test_access_calls_reach_the_access_routes(self):
        remote = client.Remote("https://p.example", "tok")
        self.answer = {"organization_members": 2, "services": []}

        audit = remote.access_audit("github", organization="acme")

        self.assertEqual(audit.organization_members, 2)
        self.assertEqual(
            self.seen["url"], "https://p.example/api/v1/access/audit?service=github"
        )
        self.assertEqual(self.seen["organization"], "acme")

        self.answer = {"dry_run": True}

        for call, method, path, body in (
            (
                lambda: remote.access_grant("ana@x.dev", "github", "repo/api", "push"),
                "POST",
                "people/ana%40x.dev/grants",
                {
                    "service": "github",
                    "resource": "repo/api",
                    "level": "push",
                    "account": None,
                    "apply": False,
                },
            ),
            (
                lambda: remote.access_revoke("ana@x.dev", "github", "repo/api"),
                "DELETE",
                "people/ana%40x.dev/grants/github/repo/api?apply=false",
                None,
            ),
            (
                lambda: remote.access_offboard("ana@x.dev", apply=True),
                "DELETE",
                "people/ana%40x.dev?apply=true&remove_from_platform=false",
                None,
            ),
            (
                lambda: remote.access_sync(links={"a@x.dev": {"github": "a"}}),
                "POST",
                "syncs",
                {
                    "service": None,
                    "apply": False,
                    "reimport": False,
                    "links": {"a@x.dev": {"github": "a"}},
                },
            ),
        ):
            with self.subTest(path=path):
                self.assertTrue(call().dry_run)
                self.assertEqual(self.seen["method"], method)
                self.assertEqual(
                    self.seen["url"], f"https://p.example/api/v1/access/{path}"
                )
                self.assertEqual(self.seen["body"], body)

    def test_a_project_and_an_invitation_carry_their_team_choices(self):
        remote = client.Remote("https://p.example", "tok")
        row = {
            "id": "i1",
            "status": "pending",
            "expires_at": "2026-12-01T00:00:00",
            "created_at": "2026-11-24T00:00:00",
            "inviter": "Ana",
            "team_roles": [{"id": "t1", "name": "Core", "role": "viewer"}],
        }

        for call, answer, path, body in (
            (
                lambda: remote.create_project("Shop", "d", team_id="t1"),
                {"id": "p1", "name": "Shop", "slug": "shop"},
                "projects",
                {"name": "Shop", "description": "d", "team_id": "t1"},
            ),
            (
                lambda: remote.create_project("Shop"),
                {"id": "p1", "name": "Shop", "slug": "shop"},
                "projects",
                {"name": "Shop", "description": ""},
            ),
            (
                lambda: remote.invite(
                    "b@x.io", "member", teams=[{"team_id": "t1", "role": "viewer"}]
                ),
                row,
                "invitations",
                {
                    "email": "b@x.io",
                    "role": "member",
                    "teams": [{"team_id": "t1", "role": "viewer"}],
                },
            ),
        ):
            with self.subTest(path=path, body=body):
                self.answer = answer
                call()
                self.assertEqual(self.seen["method"], "POST")
                self.assertEqual(self.seen["url"], f"https://p.example/api/v1/{path}")
                self.assertEqual(self.seen["body"], body)

        self.assertEqual(call().team_roles[0].role, "viewer")
        self.answer = {}

    def test_organization_changes_reach_the_resource_routes(self):
        remote = client.Remote("https://p.example", "tok")
        self.answer = {"ok": True}

        for call, method, path, body in (
            (
                lambda: remote.add_team_member("t1", "u1"),
                "POST",
                "teams/t1/members",
                {"user_id": "u1", "role": "developer"},
            ),
            (
                lambda: remote.add_team_member("t1", "u1", "maintainer"),
                "POST",
                "teams/t1/members",
                {"user_id": "u1", "role": "maintainer"},
            ),
            (
                lambda: remote.set_team_member_role("t1", "u1", "viewer"),
                "PUT",
                "teams/t1/members/u1",
                {"role": "viewer"},
            ),
            (
                lambda: remote.assign_project_team("p1", None),
                "PUT",
                "projects/p1/team",
                {"team_id": None},
            ),
            (
                lambda: remote.set_member_role("u1", "admin"),
                "PATCH",
                "members/u1",
                {"role": "admin"},
            ),
        ):
            with self.subTest(path=path):
                call()
                self.assertEqual(self.seen["method"], method)
                self.assertEqual(self.seen["url"], f"https://p.example/api/v1/{path}")
                self.assertEqual(self.seen["body"], body)

        self.answer = {}
        remote.set_cloud("p1", "docker")
        self.assertEqual(self.seen["method"], "PUT")
        self.assertEqual(
            self.seen["url"], "https://p.example/api/v1/projects/-/apps/p1/cloud"
        )

    def test_the_host_checks_reach_the_neutral_access_routes(self):
        remote = client.Remote("https://p.example", "tok")
        self.answer = {"org": "acme", "repos": []}

        protection = remote.branch_protection("api", organization="acme", host="gitlab")

        self.assertEqual(protection.org, "acme")
        self.assertEqual(
            self.seen["url"],
            "https://p.example/api/v1/access/branch-protection?repo=api&host=gitlab",
        )
        self.assertEqual(self.seen["organization"], "acme")

        settings = remote.repo_settings()

        self.assertEqual(settings.repos, [])
        self.assertEqual(
            self.seen["url"], "https://p.example/api/v1/access/repo-settings"
        )

    def test_a_repository_settings_change_is_a_dry_run_unless_applied(self):
        remote = client.Remote("https://p.example", "tok")
        self.answer = {"org": "acme", "apply": False, "repos": []}

        plan = remote.set_repo_settings(
            delete_branch_on_merge=True, organization="acme", host="github"
        )

        self.assertEqual(plan.org, "acme")
        self.assertEqual(self.seen["method"], "PUT")
        self.assertEqual(
            self.seen["url"], "https://p.example/api/v1/access/repo-settings"
        )
        self.assertEqual(
            self.seen["body"],
            {
                "delete_branch_on_merge": True,
                "allow_auto_merge": None,
                "repo": None,
                "host": "github",
                "apply": False,
            },
        )

    def test_a_repository_settings_change_the_policy_holds_answers_the_approval(self):
        remote = client.Remote("https://p.example", "tok")
        self.answer = {"approval": "ap1", "message": "waiting for approval: ap1"}

        held = remote.set_repo_settings(allow_auto_merge=True, apply=True)

        self.assertEqual(held.approval, "ap1")

    def test_the_default_repository_settings_are_read_and_replaced(self):
        remote = client.Remote("https://p.example", "tok")
        self.answer = {"delete_branch_on_merge": True, "allow_auto_merge": None}

        found = remote.repo_settings_default(organization="acme")

        self.assertTrue(found.delete_branch_on_merge)
        self.assertEqual(self.seen["method"], "GET")
        self.assertEqual(
            self.seen["url"], "https://p.example/api/v1/access/repo-settings/default"
        )

        remote.set_repo_settings_default(delete_branch_on_merge=True)

        self.assertEqual(self.seen["method"], "PUT")
        self.assertEqual(
            self.seen["body"],
            {"delete_branch_on_merge": True, "allow_auto_merge": None},
        )

    def test_the_protection_default_is_read_and_replaced(self):
        remote = client.Remote("https://p.example", "tok")
        self.answer = {"enforce": False}

        found = remote.protection_default(organization="acme")

        self.assertFalse(found.enforce)
        self.assertEqual(self.seen["method"], "GET")
        self.assertEqual(
            self.seen["url"], "https://p.example/api/v1/settings/protection"
        )

        remote.set_protection_default(True)

        self.assertEqual(self.seen["method"], "PUT")
        self.assertEqual(self.seen["body"], {"enforce": True})

    def test_github_checks_reach_the_access_routes(self):
        remote = client.Remote("https://p.example", "tok")
        self.answer = {"org": "acme", "repos": []}

        protection = remote.github_branch_protection("api", organization="acme")

        self.assertEqual(protection.org, "acme")
        self.assertEqual(
            self.seen["url"],
            "https://p.example/api/v1/access/github/branch-protection?repo=api",
        )
        self.assertEqual(self.seen["organization"], "acme")

        settings = remote.github_repo_settings()

        self.assertEqual(settings.repos, [])
        self.assertEqual(
            self.seen["url"], "https://p.example/api/v1/access/github/repo-settings"
        )

    def test_answers_come_back_as_the_schemas(self):
        remote = client.Remote("https://p.example", "tok")
        self.rows = [
            {
                "id": "p1",
                "name": "Shop",
                "slug": "shop",
                "apps": [{"id": "d1", "name": "orders", "registry_id": "r1"}],
                "organization": {"id": "o1", "name": "Acme"},
                "tearing_down": False,
            }
        ]

        (project,) = remote.projects()

        self.assertIsInstance(project, schemas.ProjectRow)
        self.assertEqual(project.apps[0].registry_id, "r1")
        self.assertEqual(project.organization.id, "o1")
        self.assertIs(project.model_extra["tearing_down"], False)

        self.assertIsInstance(remote.release("p1", "minor"), schemas.ReleasePreview)

        self.answer = {
            "user": {"email": "me@example.com"},
            "permissions": {"app.release": True},
        }
        who = remote.whoami()

        self.assertIsInstance(who, schemas.Me)
        self.assertEqual(who.user["email"], "me@example.com")
        self.assertIsNone(who.organization)

        self.answer = None
        self.assertEqual(remote.whoami().permissions, {})

    def test_me_names_the_role_by_its_label_first(self):
        self.assertEqual(
            schemas.Me(role="admin", role_label="Admin").role_name, "Admin"
        )
        self.assertEqual(schemas.Me(role="admin").role_name, "admin")
        self.assertIsNone(schemas.Me().role_name)

    def test_an_answer_missing_a_guaranteed_field_is_refused(self):
        remote = client.Remote("https://p.example", "tok")
        self.answer = {"next": "1.1.0"}

        with self.assertRaises(ValidationError):
            remote.release("p1")

    def test_from_credentials_requires_login(self):
        with self.assertRaisesRegex(ActionPlatformError, "login"):
            client.Remote.from_credentials()


JWT = "aaaa.bbbb.cccc"


class LoginWithTokenTest(LoginCase):
    def test_keeps_the_token_once_the_platform_accepts_it(self):
        self.answers()
        self.patch(
            client,
            "_request",
            lambda method, url, body=None, token=None, **kw: (
                self.calls.append((method, url, token))
                or {"user": {"email": "me@example.com"}, "scope": ["read", "write"]}
            ),
        )

        creds, who = client.login_with_token("https://p.example/", f" {JWT}\n")

        self.assertEqual(
            creds, credentials.Credentials("https://p.example", JWT, "read write")
        )
        self.assertEqual(credentials.load(), creds)
        self.assertEqual(who.user["email"], "me@example.com")
        self.assertEqual(self.calls, [("GET", "https://p.example/api/v1/me", JWT)])
        self.assertEqual(self.opened, [])

    def test_a_refused_or_malformed_token_is_not_saved(self):
        def refuse(*args, **kwargs):
            raise client.RemoteError(401, "unauthorized")

        self.patch(client, "_request", refuse)

        with self.assertRaisesRegex(ActionPlatformError, "invalid, expired or revoked"):
            client.login_with_token("https://p.example", JWT)

        with self.assertRaisesRegex(ActionPlatformError, "not an API token"):
            client.login_with_token("https://p.example", "session-token")

        self.assertIsNone(credentials.load())


class NaiveTimestampTest(TempCase):
    def test_naive_reads_as_utc(self):
        row = schemas.ScopeRow.model_validate(
            {
                "id": "s1",
                "name": "dev",
                "kind": "dev",
                "criticality": "low",
                "created_at": "2026-11-25T15:19:06.451527",
            }
        )

        self.assertIsNotNone(row.created_at.tzinfo)
        self.assertTrue(row.model_dump(mode="json")["created_at"].endswith("Z"))


class RedirectCredentialsTest(unittest.TestCase):
    def setUp(self):
        self.platform = Server()
        self.elsewhere = Server()
        self.addCleanup(self.platform.close)
        self.addCleanup(self.elsewhere.close)
        self.remote = client.Remote(self.platform.url, "tok")

    def headers_at(self, server: Server, path: str) -> dict[str, str]:
        return next(h for p, h in server.seen if p == path)

    def test_a_redirect_on_the_platform_keeps_the_token(self):
        self.platform.redirect("/api/v1/apps", f"{self.platform.url}/api/v1/moved")
        self.platform.json("/api/v1/moved", [])

        self.remote._call("GET", "apps", organization="acme")
        seen = self.headers_at(self.platform, "/api/v1/moved")

        self.assertEqual(seen["authorization"], "Bearer tok")
        self.assertEqual(seen["x-organization"], "acme")

    def test_a_redirect_to_another_port_drops_the_token(self):
        self.platform.redirect("/api/v1/apps", f"{self.elsewhere.url}/landing")
        self.elsewhere.json("/landing", [])

        self.remote._call("GET", "apps", organization="acme")
        seen = self.headers_at(self.elsewhere, "/landing")

        self.assertNotIn("authorization", seen)
        self.assertNotIn("x-organization", seen)
        self.assertNotIn("x-action-platform-client", seen)
        self.assertNotIn("cookie", seen)
