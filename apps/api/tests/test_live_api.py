"""Live over HTTP: a batch from Action Studio through the CLI, the reads the web loads, the settings that decide who sees them, and the stream replayed from an id."""

from __future__ import annotations

import json
import unittest
from datetime import datetime, timedelta, timezone

from tests.roles import RoleCase

try:
    from fastapi.testclient import TestClient
except ImportError:
    TestClient = None

EVENTS = "/api/v1/live/events"
TASKS = "/api/v1/live/tasks"
STREAM = "/api/v1/live/stream"
SETTINGS = "/api/v1/projects/{}/live/settings"
MACHINE = {
    "id": "6f1c0000-acme",
    "name": "acme-laptop",
    "os": "darwin",
    "studio_version": "1.150.0",
}
AT = "2026-12-16T19:48:29Z"


@unittest.skipUnless(TestClient, "fastapi is not installed")
class LiveCase(RoleCase):
    def setUp(self):
        super().setUp()
        self.register()
        self.as_role("owner")
        self.write = self.token("read write")

    def share(self, project: str = "p1", **values) -> dict:
        body = {"enabled": True, "audience": "team", "detail": "logs", **values}
        res = self.client.put(SETTINGS.format(project), json=body, headers=self.h())
        assert res.status_code == 200, res.text

        return res.json()

    def event(self, seq: int, type: str, remote: str | None = None, **data) -> dict:
        return {
            "seq": seq,
            "type": type,
            "at": AT,
            "app": {"name": "demo", "remote": remote or self.url},
            "data": data,
        }

    def created(self, seq: int, task: str = "T-1", **extra) -> dict:
        return self.event(
            seq,
            "task.created",
            task_id=task,
            title=f"Fix the {task} checkout",
            source={"kind": "manual"},
            app_names=["demo"],
            **extra,
        )

    def publish(self, events: list[dict], token: str | None = None, status=200):
        res = self.client.post(
            EVENTS,
            json={"machine": MACHINE, "events": events},
            headers=self.h(token or self.write),
        )
        assert res.status_code == status, res.text

        return res.json()

    def tasks(self, token: str | None = None, **params) -> dict:
        res = self.client.get(TASKS, params=params, headers=self.h(token))
        assert res.status_code == 200, res.text

        return res.json()

    def last_seq(self) -> int:
        from app.modules.live.models import LiveMachine

        with self.app.state.db.session() as s:
            return s.query(LiveMachine).one().last_seq


class IngestTest(LiveCase):
    def setUp(self):
        super().setUp()
        self.share()

    def test_a_batch_shows_up_in_the_tasks(self):
        answer = self.publish(
            [
                self.created(1),
                self.event(
                    2, "task.stage", task_id="T-1", stage="implement", status="started"
                ),
                self.event(
                    3,
                    "task.links",
                    task_id="T-1",
                    pull_request_url="https://github.com/acme/demo/pull/7",
                ),
            ]
        )

        self.assertEqual(
            answer, {"accepted": 3, "duplicates": 0, "rejected": [], "last_seq": 3}
        )
        [task] = self.tasks()["items"]
        self.assertEqual(task["task_id"], "T-1")
        self.assertEqual(task["stage"], "implement")
        self.assertEqual(task["status"], "running")
        self.assertEqual(task["project"], {"id": "p1", "name": "Web"})
        self.assertEqual(task["machine"], {"id": MACHINE["id"], "name": "acme-laptop"})
        self.assertEqual(
            task["links"]["pull_request_url"], "https://github.com/acme/demo/pull/7"
        )
        self.assertEqual(task["detail"], "logs")

        detail = self.client.get(f"{TASKS}/{task['key']}", headers=self.h()).json()
        self.assertEqual([s["stage"] for s in detail["stages"]], ["implement"])

    def test_the_same_batch_twice_changes_nothing(self):
        batch = [
            self.created(1),
            self.event(2, "task.finished", task_id="T-1", outcome="done", summary="ok"),
        ]
        self.publish(batch)
        before = self.tasks()

        again = self.publish(batch)

        self.assertEqual(
            again, {"accepted": 0, "duplicates": 2, "rejected": [], "last_seq": 2}
        )
        self.assertEqual(self.tasks(), before)

    def test_events_are_applied_in_seq_order_whatever_order_they_came_in(self):
        answer = self.publish(
            [
                self.event(
                    2, "task.stage", task_id="T-1", stage="decide", status="started"
                ),
                self.created(1),
            ]
        )

        self.assertEqual(answer["accepted"], 2)
        self.assertEqual(self.tasks()["items"][0]["stage"], "decide")

    def test_a_gap_in_seq_is_accepted(self):
        self.publish([self.created(1)])

        answer = self.publish([self.created(7, "T-2")])

        self.assertEqual(answer["accepted"], 1)
        self.assertEqual(answer["last_seq"], 7)

    def test_an_unknown_repository_is_project_not_found(self):
        answer = self.publish(
            [self.created(1, remote="https://github.com/acme/elsewhere.git")]
        )

        self.assertEqual(
            answer["rejected"], [{"seq": 1, "reason": "project_not_found"}]
        )
        self.assertEqual(self.tasks()["items"], [])

    def test_a_project_that_does_not_share_stores_nothing(self):
        self.share(enabled=False)

        answer = self.publish([self.created(1)])

        self.assertEqual(answer["rejected"], [{"seq": 1, "reason": "sharing_off"}])
        self.share()
        self.assertEqual(self.tasks()["items"], [])

    def test_a_role_without_app_flow_is_no_permission(self):
        self.as_role("viewer")

        answer = self.publish([self.created(1)])

        self.assertEqual(answer["rejected"], [{"seq": 1, "reason": "no_permission"}])

    def test_a_read_token_cannot_publish(self):
        self.publish([self.created(1)], token=self.token("read"), status=403)

    def test_an_unknown_field_is_invalid(self):
        answer = self.publish([self.created(1, prompt="the whole prompt")])

        self.assertEqual(answer["rejected"], [{"seq": 1, "reason": "invalid"}])

    def test_501_events_are_too_many(self):
        events = [self.created(i, f"T-{i}") for i in range(1, 502)]

        answer = self.publish(events, status=413)

        self.assertEqual(answer["detail"]["code"], "batch_too_large")

    def test_a_body_over_256_kb_is_too_large(self):
        lines = [{"at": AT, "text": "x" * 2000} for _ in range(140)]

        self.publish(
            [self.created(1), self.event(2, "task.log", task_id="T-1", lines=lines)],
            status=413,
        )

    def test_an_event_that_fails_rolls_the_whole_call_back(self):
        from app.modules.live.services import ingest

        self.publish([self.created(1)])

        def broken(*_):
            raise RuntimeError("boom")

        saved = ingest.HANDLERS["task.stage"]
        ingest.HANDLERS["task.stage"] = broken

        try:
            with self.assertRaises(RuntimeError):
                self.publish(
                    [
                        self.created(2, "T-2"),
                        self.event(
                            3,
                            "task.stage",
                            task_id="T-1",
                            stage="decide",
                            status="started",
                        ),
                    ]
                )
        finally:
            ingest.HANDLERS["task.stage"] = saved

        self.assertEqual(self.last_seq(), 1)
        self.assertEqual(len(self.tasks()["items"]), 1)

    def test_the_person_is_the_tokens(self):
        self.publish([self.created(1, person_id="someone-else")])

        from app.modules.live.models import LiveTask

        with self.app.state.db.session() as s:
            self.assertEqual(s.query(LiveTask).count(), 0)

        self.publish([self.created(2)])

        with self.app.state.db.session() as s:
            self.assertEqual(s.query(LiveTask).one().person_id, self.user_id)


class LogsTest(LiveCase):
    def setUp(self):
        super().setUp()
        self.share()
        self.publish([self.created(1)])
        self.key = self.tasks()["items"][0]["key"]

    def lines(self, **params) -> dict:
        res = self.client.get(
            f"{TASKS}/{self.key}/logs", params=params, headers=self.h()
        )
        assert res.status_code == 200, res.text

        return res.json()

    def test_a_line_carrying_a_token_is_stored_masked(self):
        secret = "ghp_" + "a1B2c3D4e5F6g7H8i9J0k1L2m3N4o5P6q7R8"
        self.publish(
            [
                self.event(
                    2,
                    "task.log",
                    task_id="T-1",
                    lines=[{"at": AT, "text": f"push with {secret}"}],
                )
            ]
        )

        [line] = self.lines()["lines"]

        self.assertNotIn(secret, line["text"])
        self.assertTrue(line["text"].startswith("push with "))

    def test_lines_are_cut_at_2_kb_and_the_log_at_5000_lines(self):
        from app.modules.live.services import ingest

        saved = ingest.MAX_LINES
        ingest.MAX_LINES = 3

        try:
            self.publish(
                [
                    self.event(
                        2,
                        "task.log",
                        task_id="T-1",
                        lines=[{"at": AT, "text": "y" * 3000}]
                        + [{"at": AT, "text": f"line {i}"} for i in range(5)],
                    )
                ]
            )
        finally:
            ingest.MAX_LINES = saved

        lines = self.lines()["lines"]

        self.assertEqual(len(lines[0]["text"]), 2048)
        self.assertEqual(
            [x["text"] for x in lines[1:]], ["line 0", "line 1", "[log truncated]"]
        )

    def test_status_detail_gives_no_lines(self):
        self.publish(
            [
                self.event(
                    2, "task.log", task_id="T-1", lines=[{"at": AT, "text": "hello"}]
                )
            ]
        )
        self.share(detail="status")

        self.assertEqual(
            self.lines(), {"lines": [], "detail": "status_only", "next_after": None}
        )


class StepsTest(LiveCase):
    def setUp(self):
        super().setUp()
        self.share()
        self.publish([self.created(1)])
        self.key = self.tasks()["items"][0]["key"]

    def step(self, seq: int, step_id: str = "S-1", **over) -> dict:
        step = {
            "step_id": step_id,
            "app_name": "demo",
            "title": "Check the changelog",
            "tool": "shell",
            "effect": "read",
            "status": "running",
            **over,
        }

        return self.event(
            seq,
            "task.stage",
            task_id="T-1",
            stage="implement",
            status="started",
            step=step,
        )

    def detail(self) -> dict:
        res = self.client.get(f"{TASKS}/{self.key}", headers=self.h())
        assert res.status_code == 200, res.text

        return res.json()

    def test_a_stage_without_a_step_is_read_as_before(self):
        answer = self.publish(
            [self.event(2, "task.stage", task_id="T-1", stage="decide", status="done")]
        )

        self.assertEqual(answer["accepted"], 1)
        detail = self.detail()
        self.assertEqual(detail["steps"], [])
        self.assertEqual([s["stage"] for s in detail["stages"]], ["decide"])

    def test_a_step_is_stored_and_the_stage_is_kept(self):
        answer = self.publish([self.step(2)])

        self.assertEqual(answer["rejected"], [])
        detail = self.detail()
        self.assertEqual(detail["stage"], "implement")
        [step] = detail["steps"]
        self.assertEqual(
            {k: v for k, v in step.items() if k != "at"},
            {
                "step_id": "S-1",
                "app_name": "demo",
                "title": "Check the changelog",
                "tool": "shell",
                "effect": "read",
                "status": "running",
                "output": None,
                "error": None,
            },
        )

    def test_the_last_write_wins_and_the_first_appearance_keeps_the_order(self):
        self.publish(
            [
                self.step(2, "S-1"),
                self.step(
                    3, "S-2", title="Open the issue", effect="externalReversible"
                ),
                self.step(4, "S-1", status="done", output="all clear"),
                self.step(
                    5,
                    "S-2",
                    effect="externalReversible",
                    status="failed",
                    error="no access",
                ),
            ]
        )

        steps = self.detail()["steps"]

        self.assertEqual([s["step_id"] for s in steps], ["S-1", "S-2"])
        self.assertEqual(
            (steps[0]["status"], steps[0]["output"]), ("done", "all clear")
        )
        self.assertEqual(
            (steps[1]["status"], steps[1]["error"]), ("failed", "no access")
        )
        self.assertEqual(steps[1]["effect"], "externalReversible")

    def test_one_step_per_app_for_the_same_step_id(self):
        other = self.step(3)
        other["data"]["step"]["app_name"] = "api"
        self.publish([self.step(2), other])

        self.assertEqual(
            sorted(s["app_name"] for s in self.detail()["steps"]), ["api", "demo"]
        )

    def test_repeated_stage_events_add_no_stage_rows(self):
        self.publish(
            [
                self.event(
                    2, "task.stage", task_id="T-1", stage="implement", status="started"
                ),
                self.step(3),
                self.step(4, status="done"),
            ]
        )

        self.assertEqual(len(self.detail()["stages"]), 1)

    def test_text_is_redacted_and_cut_at_2048(self):
        secret = "ghp_" + "a1B2c3D4e5F6g7H8i9J0k1L2m3N4o5P6q7R8"
        self.publish(
            [
                self.step(
                    2,
                    title="t" * 3000,
                    output=f"token {secret}",
                    error="e" * 3000,
                )
            ]
        )

        [step] = self.detail()["steps"]

        self.assertEqual(len(step["title"]), 2048)
        self.assertEqual(len(step["error"]), 2048)
        self.assertNotIn(secret, step["output"])

    def test_a_bad_effect_or_status_is_rejected(self):
        answer = self.publish(
            [self.step(2, effect="nuclear"), self.step(3, status="exploded")]
        )

        self.assertEqual(
            answer["rejected"],
            [{"seq": 2, "reason": "invalid"}, {"seq": 3, "reason": "invalid"}],
        )
        self.assertEqual(self.detail()["steps"], [])

    def test_log_lines_carry_their_step(self):
        self.publish(
            [
                self.event(
                    2,
                    "task.log",
                    task_id="T-1",
                    step_id="S-1",
                    lines=[{"at": AT, "text": "from the step"}],
                ),
                self.event(
                    3, "task.log", task_id="T-1", lines=[{"at": AT, "text": "plain"}]
                ),
            ]
        )

        res = self.client.get(f"{TASKS}/{self.key}/logs", headers=self.h())

        self.assertEqual(
            [(x["text"], x["step_id"]) for x in res.json()["lines"]],
            [("from the step", "S-1"), ("plain", None)],
        )

    def test_step_lines_share_the_task_budget(self):
        from app.modules.live.services import ingest

        saved = ingest.MAX_LINES
        ingest.MAX_LINES = 3

        try:
            self.publish(
                [
                    self.event(
                        2,
                        "task.log",
                        task_id="T-1",
                        lines=[{"at": AT, "text": "one"}, {"at": AT, "text": "two"}],
                    ),
                    self.event(
                        3,
                        "task.log",
                        task_id="T-1",
                        step_id="S-1",
                        lines=[{"at": AT, "text": f"s{i}"} for i in range(4)],
                    ),
                ]
            )
        finally:
            ingest.MAX_LINES = saved

        res = self.client.get(f"{TASKS}/{self.key}/logs", headers=self.h())

        self.assertEqual(
            [x["text"] for x in res.json()["lines"]],
            ["one", "two", "s0", "[log truncated]"],
        )

    def test_status_detail_hides_output_and_error(self):
        self.publish([self.step(2, output="out", error="err")])
        self.share(detail="status")

        [step] = self.detail()["steps"]

        self.assertEqual(step["title"], "Check the changelog")
        self.assertIsNone(step["output"])
        self.assertIsNone(step["error"])

    def test_the_stream_carries_the_step_without_its_text(self):
        from app.modules.live.models import LiveEvent

        self.publish([self.step(2, output="out")])

        with self.app.state.db.session() as s:
            rows = s.query(LiveEvent).filter(LiveEvent.type == "task.stage").all()
            payload = json.loads(rows[-1].payload)

        self.assertEqual(payload["step"]["step_id"], "S-1")
        self.assertEqual(payload["step"]["status"], "running")
        self.assertNotIn("output", payload["step"])


class ReadsTest(LiveCase):
    def setUp(self):
        super().setUp()
        self.share()

    def test_pages_go_newest_first_and_end(self):
        from app.modules.live.models import LiveTask

        self.publish([self.created(i, f"T-{i}") for i in range(1, 6)])

        with self.app.state.db.session() as s:
            for row in s.query(LiveTask):
                row.started_at = datetime(2026, 12, 1) + timedelta(
                    minutes=int(row.task_id[2:])
                )

        first = self.tasks(limit=2)
        second = self.tasks(limit=2, cursor=first["next_cursor"])
        third = self.tasks(limit=2, cursor=second["next_cursor"])

        ids = [t["task_id"] for page in (first, second, third) for t in page["items"]]
        self.assertEqual(ids, ["T-5", "T-4", "T-3", "T-2", "T-1"])
        self.assertIsNone(third["next_cursor"])

    def test_a_machine_is_online_under_90_seconds(self):
        from app.core.shared.clock import now
        from app.modules.live.models import LiveMachine
        from app.modules.live.services import online

        self.publish(
            [
                self.created(1),
                self.event(2, "machine.heartbeat", running_tasks=1, active_routines=0),
            ]
        )
        moment = now()

        self.assertTrue(online(moment - timedelta(seconds=89), moment))
        self.assertFalse(online(moment - timedelta(seconds=91), moment))

        with self.app.state.db.session() as s:
            s.query(LiveMachine).one().last_seen_at = now() - timedelta(seconds=91)

        [machine] = self.client.get("/api/v1/live/machines", headers=self.h()).json()[
            "items"
        ]
        self.assertFalse(machine["online"])
        self.assertEqual(machine["running_tasks"], 1)

    def test_a_hidden_project_looks_absent(self):
        self.publish([self.created(1)])
        key = self.tasks()["items"][0]["key"]
        self.share(audience="me")
        bea = self.second_member()

        self.assertEqual(self.tasks(bea)["items"], [])
        self.assertEqual(self.tasks(bea, project_id="p1")["items"], [])
        missing = self.client.get(f"{TASKS}/{key}", headers=self.h(bea))
        unknown = self.client.get(f"{TASKS}/nope", headers=self.h(bea))
        self.assertEqual(missing.status_code, 404)
        self.assertEqual(missing.json(), unknown.json())
        self.assertEqual(len(self.tasks()["items"]), 1)

    def test_routines_and_their_runs(self):
        self.publish(
            [
                self.event(
                    1,
                    "routine.upsert",
                    routine_id="R-3",
                    name="Nightly deps",
                    schedule_label="Every night",
                    cron="0 2 * * *",
                    state="active",
                    autonomy="safe",
                    app_names=["demo"],
                    skill_names=["deps"],
                ),
                self.event(
                    2,
                    "routine.run",
                    routine_id="R-3",
                    run_id="run-1",
                    status="started",
                    task_ids=["T-9"],
                ),
            ]
        )

        [routine] = self.client.get("/api/v1/live/routines", headers=self.h()).json()[
            "items"
        ]
        runs = self.client.get(
            f"/api/v1/live/routines/{routine['key']}/runs", headers=self.h()
        ).json()

        self.assertEqual(routine["skill_names"], ["deps"])
        self.assertTrue(routine["online"])
        self.assertEqual([r["run_id"] for r in runs["items"]], ["run-1"])

    def test_status_says_who_may_publish_and_what_shares(self):
        status = self.client.get(
            "/api/v1/live/status", headers=self.h(self.write)
        ).json()
        read = self.client.get(
            "/api/v1/live/status", headers=self.h(self.token("read"))
        ).json()

        self.assertEqual(
            status,
            {
                "can_publish": True,
                "projects": [{"id": "p1", "name": "Web", "enabled": True}],
            },
        )
        self.assertFalse(read["can_publish"])

    def second_member(self) -> str:
        """Bea, a developer in the team owning `p1`, signed in."""
        from sqlalchemy import update

        from app.core.db.models import Project, Team, TeamMember, User

        added = self.client.post(
            "/api/auth/members",
            json={
                "organization_id": self.org["id"],
                "name": "Bea",
                "email": "bea@example.com",
                "password": "password1",
                "role": "member",
            },
            headers=self.h(),
        )
        assert added.status_code == 201, added.text

        with self.app.state.db.session() as s:
            s.execute(
                update(User)
                .where(User.email == "bea@example.com")
                .values(must_change_password=False)
            )
            bea = s.query(User).filter(User.email == "bea@example.com").one()
            s.add(
                Team(id="t-web", organization_id=self.org["id"], name="Web", slug="web")
            )
            s.flush()
            s.get(Project, "p1").team_id = "t-web"
            s.add(
                TeamMember(
                    id="tm-bea", team_id="t-web", user_id=bea.id, role="developer"
                )
            )

        signed = self.client.post(
            "/api/auth/sign-in",
            json={"email": "bea@example.com", "password": "password1"},
        )
        assert signed.status_code == 200, signed.text

        return signed.json()["session"]["token"]


class SettingsTest(LiveCase):
    def test_a_project_without_settings_does_not_share(self):
        res = self.client.get(SETTINGS.format("p1"), headers=self.h())

        self.assertEqual(
            res.json(), {"enabled": False, "audience": "team", "detail": "status"}
        )

    def test_a_change_needs_project_manage_and_is_audited(self):
        self.share(audience="org")

        from app.core.db.models import AuditEvent

        with self.app.state.db.session() as s:
            [row] = (
                s.query(AuditEvent)
                .filter(AuditEvent.kind == "live.settings_changed")
                .all()
            )
            payload = json.loads(row.payload)

        self.assertEqual(payload["before"]["enabled"], False)
        self.assertEqual(payload["after"]["audience"], "org")

        self.as_role("developer")
        refused = self.client.put(
            SETTINGS.format("p1"), json={"enabled": False}, headers=self.h()
        )
        self.assertEqual(refused.status_code, 403)

    def test_an_extra_field_is_refused(self):
        res = self.client.put(
            SETTINGS.format("p1"),
            json={"enabled": True, "prompt": "x"},
            headers=self.h(),
        )

        self.assertEqual(res.status_code, 422)


class StreamTest(LiveCase):
    def setUp(self):
        super().setUp()
        self.share()

    def frames(
        self, token: str | None = None, last: int | None = None, **params
    ) -> list[tuple[str, str, str]]:
        headers = self.h(token)

        if last is not None:
            headers["Last-Event-ID"] = str(last)

        res = self.client.get(
            STREAM, params={"follow": "false", **params}, headers=headers
        )
        assert res.status_code == 200, res.text
        self.assertEqual(res.headers["cache-control"], "no-cache, no-transform")
        self.assertEqual(res.headers["x-accel-buffering"], "no")

        found = []

        for block in res.text.split("\n\n"):
            fields = dict(
                line.split(": ", 1)
                for line in block.splitlines()
                if ": " in line and not line.startswith(":")
            )

            if "event" in fields:
                found.append((fields.get("id", ""), fields["event"], fields["data"]))

        return found

    def event_ids(self, type: str | None = None) -> list[int]:
        from app.modules.live.models import LiveEvent

        with self.app.state.db.session() as s:
            return [
                r.id
                for r in s.query(LiveEvent).order_by(LiveEvent.id)
                if type is None or r.type == type
            ]

    def test_replay_from_the_last_event_id(self):
        self.publish(
            [
                self.created(1),
                self.event(
                    2, "task.stage", task_id="T-1", stage="decide", status="started"
                ),
            ]
        )
        ids = self.event_ids()
        created = self.event_ids("task.created")[0]

        replayed = self.frames(last=created)

        self.assertEqual(
            [int(i) for i, _, _ in replayed], [i for i in ids if i > created]
        )
        self.assertEqual([e for _, e, _ in replayed], ["task.stage", "machine.online"])
        self.assertEqual(json.loads(replayed[0][2])["stage"], "decide")

    def test_without_an_id_the_stream_starts_after_the_newest(self):
        self.publish([self.created(1)])

        self.assertEqual(self.frames(), [])

    def test_a_gap_too_old_sends_reset(self):
        from app.modules.live.models import LiveEvent

        self.publish([self.created(1), self.created(2, "T-2")])

        with self.app.state.db.session() as s:
            for row in s.query(LiveEvent):
                row.at = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(
                    minutes=11
                )

        self.assertEqual([e for _, e, _ in self.frames(last=0)], ["reset"])

    def test_a_pruned_gap_sends_reset(self):
        self.publish([self.created(1)])
        newest = self.event_ids()[-1]

        from app.modules.live.models import LiveEvent

        with self.app.state.db.session() as s:
            s.query(LiveEvent).filter(LiveEvent.id < newest).delete()

        self.assertEqual([e for _, e, _ in self.frames(last=newest - 3)], ["reset"])

    def test_an_event_of_a_hidden_project_never_reaches_the_viewer(self):
        from app.core.db.models import Project
        from app.modules.live.models import LiveEvent, LiveProjectSetting

        self.publish([self.created(1)])

        with self.app.state.db.session() as s:
            s.add(
                Project(
                    id="p2",
                    organization_id=self.org["id"],
                    name="Ops",
                    slug="ops",
                    team_id="t-ops",
                )
            )
            s.add(
                LiveProjectSetting(
                    project_id="p2",
                    organization_id=self.org["id"],
                    enabled=True,
                    audience="team",
                    detail="logs",
                )
            )
            hidden = LiveEvent(
                organization_id=self.org["id"],
                project_id="p2",
                person_id="someone",
                type="task.created",
                ref="k",
                payload="{}",
                at=datetime.now(timezone.utc).replace(tzinfo=None),
            )
            s.add(hidden)
            s.flush()
            hidden_id = str(hidden.id)

        self.as_role("developer")
        seen = self.frames(last=0)

        self.assertIn("task.created", [e for _, e, _ in seen])
        self.assertNotIn(hidden_id, [i for i, _, _ in seen])

        self.as_role("owner")
        self.assertIn(hidden_id, [i for i, _, _ in self.frames(last=0)])

    def test_logs_are_dropped_for_status_detail(self):
        self.publish(
            [
                self.created(1),
                self.event(
                    2, "task.log", task_id="T-1", lines=[{"at": AT, "text": "hi"}]
                ),
            ]
        )
        self.share(detail="status")

        events = [e for _, e, _ in self.frames(last=0)]

        self.assertIn("task.created", events)
        self.assertNotIn("task.log", events)

    def test_a_stream_on_a_project_ends_when_it_stops_sharing(self):
        self.publish([self.created(1)])
        start = self.event_ids()[-1]
        self.share(enabled=False)
        self.client.put(SETTINGS.format("p1"), json={"enabled": True}, headers=self.h())

        seen = self.frames(last=start, project_id="p1")

        self.assertEqual([e for _, e, _ in seen], ["settings.changed"])
        self.assertFalse(json.loads(seen[0][2])["enabled"])

    def test_too_many_streams_answer_429(self):
        from app.modules.live.services import Slots

        self.app.state.live_slots = Slots(per_caller=0)

        res = self.client.get(STREAM, params={"follow": "false"}, headers=self.h())

        self.assertEqual(res.status_code, 429)
