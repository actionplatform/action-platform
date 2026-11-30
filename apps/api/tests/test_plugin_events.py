"""Approval events handed to the bundled plugins that take them: one queued delivery per plugin and route, with the organization's options, retried by the queue."""

from __future__ import annotations

import json
import unittest

from action_platform.abc import Option, Plugin
from action_platform.core.exception import ActionPlatformError
from tests.test_approval_notices import NoticeCase

try:
    from fastapi.testclient import TestClient
except ImportError:
    TestClient = None


class Chat(Plugin):
    slug = "chat"
    options = [Option("url", "URL", "secret"), Option("events", "Events")]

    def __init__(self) -> None:
        self.sent: list = []
        self.answers: dict[str, list[Exception]] = {}

    def routes(self, event, options):
        wanted = str(options.get("events") or "").split(",")

        if not options.get("url") or event.get("kind") not in wanted:
            return []

        return ["room", "room", "log"]

    def deliver(self, event, route, options):
        if self.answers.get(route):
            raise self.answers[route].pop(0)

        self.sent.append((event["kind"], route, options.get("url"), event))


def broken(event, options):
    raise RuntimeError("boom")


class Quiet(Plugin):
    slug = "quiet"


@unittest.skipUnless(TestClient, "fastapi is not installed")
class PluginEventsTest(NoticeCase):
    def setUp(self):
        super().setUp()
        from action_platform.plugins import Loaded, Plugins, PluginState, registry

        self.chat = Chat()
        self.plugins = Plugins(
            [Loaded(self.chat, "apx-chat", "1.0.0"), Loaded(Quiet(), "apx-quiet")],
            PluginState(file=self.tmp_path / "plugins.json"),
        )
        registry._current = self.plugins
        self.addCleanup(registry.reset)
        self.policy("deploy_high_medium")

    def configure(self, organization_id: str | None = None, **values) -> None:
        from app.core.auth.crypto import Sealer
        from app.services.integrations.plugins import DbOptions

        options = DbOptions(
            self.app.state.db,
            "chat",
            self.org["id"] if organization_id is None else organization_id,
            Sealer(self.app.state.secrets),
        )

        for key, value in values.items():
            options.set(key, value)

    def deliveries(self) -> list[tuple[str, str, dict]]:
        from sqlalchemy import select

        from app.core.db.models import Job

        with self.app.state.db.session() as s:
            return [
                (j.status, j.organization_id, json.loads(j.payload))
                for j in s.scalars(select(Job).where(Job.kind == "plugin_event"))
            ]

    def attempts(self) -> dict[str, int]:
        from sqlalchemy import select

        from app.core.db.models import Job

        with self.app.state.db.session() as s:
            return {
                json.loads(j.payload)["route"]: j.attempts
                for j in s.scalars(select(Job).where(Job.kind == "plugin_event"))
            }

    def events_rows(self, id: str) -> list[str]:
        from sqlalchemy import select

        from app.modules.governance.models import ApprovalEvent

        with self.app.state.db.session() as s:
            return list(
                s.scalars(
                    select(ApprovalEvent.id)
                    .where(ApprovalEvent.request_id == id)
                    .order_by(ApprovalEvent.at)
                )
            )

    def test_each_route_gets_the_envelope_with_the_organizations_options(self):
        self.configure(url="https://chat.test/hook", events="approval.requested")
        id = self.requested()
        self.work()

        self.assertEqual(
            [(k, r, u) for k, r, u, _ in self.chat.sent],
            [
                ("approval.requested", "room", "https://chat.test/hook"),
                ("approval.requested", "log", "https://chat.test/hook"),
            ],
        )
        event = self.chat.sent[0][3]
        stored = self.events(id)[0][1]
        self.assertEqual({k: v for k, v in event.items() if k != "id"}, stored)
        self.assertTrue(event["id"])
        self.assertEqual(
            event["request"]["url"], f"https://ap.example.com/approvals/{id}"
        )
        rows = self.deliveries()
        self.assertEqual({(s, o) for s, o, _ in rows}, {("done", self.org["id"])})
        self.assertNotIn("chat.test", json.dumps([p for _, _, p in rows]))
        self.assertIn("$sealed", self.option_row("url"))

    def option_row(self, key: str) -> str:
        from sqlalchemy import select

        from app.core.db.models import PluginOption

        with self.app.state.db.session() as s:
            return s.scalars(
                select(PluginOption.value).where(
                    PluginOption.plugin == "chat", PluginOption.key == key
                )
            ).one()

    def test_a_kind_the_options_leave_out_queues_nothing(self):
        self.configure(url="https://chat.test/hook", events="approval.decided")
        id = self.requested()
        self.work()

        self.assertEqual(self.chat.sent, [])
        self.assertEqual(self.deliveries(), [])

        self.decide(id, self.bea, "reject", "not today")
        self.work()

        self.assertEqual(
            [(k, r) for k, r, _, _ in self.chat.sent],
            [
                ("approval.decided", "room"),
                ("approval.decided", "log"),
            ],
        )
        decided = self.chat.sent[0][3]
        self.assertEqual(decided["request"]["status"], "rejected")
        self.assertEqual(decided["decisions"][-1]["note"], "not today")

    def test_an_event_handed_over_again_is_delivered_once_per_route(self):
        from app.modules.governance.jobs import GovernanceJobs
        from app.services.jobs.registry import JobServices

        self.configure(url="https://chat.test/hook", events="approval.requested")
        id = self.requested()
        self.work()
        event_id = self.events_rows(id)[0]

        handlers = GovernanceJobs.of(JobServices(self.app.state.db, None, None))
        again = handlers.approval_notify({"request_id": id, "event_id": event_id})
        self.work()

        self.assertEqual(again["plugins"], 0)
        self.assertEqual(len(self.chat.sent), 2)
        self.assertEqual(len(self.deliveries()), 2)

    def test_without_options_nothing_is_queued_and_the_mail_still_goes(self):
        self.requested()
        self.work()

        self.assertEqual(self.deliveries(), [])
        self.assertTrue(self.outbox.sent)

    def test_a_failure_is_retried_and_a_refusal_is_not(self):
        self.configure(url="https://chat.test/hook", events="approval.requested")
        self.chat.answers = {
            "room": [ConnectionError("down")],
            "log": [ActionPlatformError("410")],
        }
        self.requested()
        self.work()

        statuses = sorted((p["route"], s) for s, _, p in self.deliveries())
        self.assertEqual(statuses, [("log", "failed"), ("room", "done")])
        self.assertEqual([r for _, r, _, _ in self.chat.sent], ["room"])

    def test_a_plugin_switched_off_since_is_refused(self):
        from app.services.integrations.plugins import deliver

        self.configure(url="https://chat.test/hook", events="approval.requested")
        self.plugins.disable("chat")

        with self.assertRaises(ActionPlatformError):
            deliver(
                self.app.state.db,
                None,
                {
                    "organization_id": self.org["id"],
                    "plugin": "chat",
                    "route": "room",
                    "event": {"kind": "approval.requested"},
                },
            )

        self.assertEqual(self.chat.sent, [])

    def test_a_listener_that_fails_to_route_does_not_stop_the_mail(self):
        self.configure(url="https://chat.test/hook", events="approval.requested")
        self.patch(self.chat, "routes", broken)
        self.requested()
        self.work()

        self.assertEqual(self.deliveries(), [])
        self.assertTrue(self.outbox.sent)

    def other_organization(self) -> str:
        from app.core.db.models import Organization

        with self.app.state.db.session() as s:
            s.add(Organization(id="org-b", name="Beta", slug="beta"))

        return "org-b"

    def assert_platform_connection_unused(self, granted: str) -> None:
        self.setenv("AP_PLATFORM_CONNECTIONS", granted)
        self.configure("", url="https://platform.test", events="approval.requested")
        self.requested()
        self.work()

        self.assertEqual(self.deliveries(), [])
        self.assertEqual(self.chat.sent, [])
        self.assertTrue(self.outbox.sent)

    def test_the_platform_connection_never_carries_an_organizations_events(self):
        self.assert_platform_connection_unused("*")

    def test_a_named_platform_connection_never_carries_its_events(self):
        self.assert_platform_connection_unused(f"chat,{self.org['slug']}")

    def test_own_options_are_delivered_with_the_platform_connection_granted(self):
        self.setenv("AP_PLATFORM_CONNECTIONS", "*")
        self.configure("", url="https://platform.test", events="approval.requested")
        self.configure(url="https://chat.test/hook", events="approval.requested")
        self.requested()
        self.work()

        self.assertEqual(
            {(r, u) for _, r, u, _ in self.chat.sent},
            {
                ("room", "https://chat.test/hook"),
                ("log", "https://chat.test/hook"),
            },
        )

    def test_another_organizations_options_never_carry_its_events(self):
        self.setenv("AP_PLATFORM_CONNECTIONS", "*")
        other = self.other_organization()
        self.configure(other, url="https://beta.test", events="approval.requested")
        id = self.requested()
        self.work()

        self.assertEqual(self.deliveries(), [])
        self.assertEqual(self.chat.sent, [])

        self.configure(url="https://chat.test/hook", events="approval.decided")
        self.decide(id, self.bea, "reject", "not today")
        self.work()

        self.assertEqual(
            {(k, u) for k, _, u, _ in self.chat.sent},
            {("approval.decided", "https://chat.test/hook")},
        )
        self.assertEqual({o for _, o, _ in self.deliveries()}, {self.org["id"]})

    def test_a_delivery_without_an_organization_is_refused(self):
        from app.core.auth.crypto import Sealer
        from app.services.integrations.plugins import deliver

        self.configure("", url="https://platform.test", events="approval.requested")

        for organization_id in ("", None):
            with (
                self.subTest(organization_id=organization_id),
                self.assertRaises(ActionPlatformError),
            ):
                deliver(
                    self.app.state.db,
                    Sealer(self.app.state.secrets),
                    {
                        "organization_id": organization_id,
                        "plugin": "chat",
                        "route": "room",
                        "event": {"kind": "approval.requested"},
                    },
                )

        self.assertEqual(self.chat.sent, [])
