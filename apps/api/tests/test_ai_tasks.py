"""The generic `ai_task` job on a FakeProvider: off without opt-in, reuse without re-billing, the monthly limit, the routes and their permission."""

from __future__ import annotations

import json
from contextlib import contextmanager
from pathlib import Path

from pydantic import BaseModel

from action_platform.abc.ai import AIInput
from action_platform.core.ai import AITask, Validated
from action_platform.core.repo_view import LocalView
from action_platform.providers.ai import FakeProvider
from app.core.errors import Forbidden
from app.repositories.ai import AiStore
from app.services.ai import (
    AiTasks,
    ProviderFactory,
    TaskSpec,
    payload_of,
    register_task,
    unregister_task,
)
from app.services.jobs.queue import JobQueue
from tests.test_access import GateCase

KEY = "xai-0123456789abcdefWXYZ"


class Summary(BaseModel):
    text: str


class ReadmeTask(AITask[LocalView, Summary]):
    name = "readme_summary"
    schema = Summary

    def system_prompt(self) -> str:
        return "Summarize the README."

    def collect(self, source: LocalView) -> list[AIInput]:
        found = [self.file(source, path) for path in ("README.md", ".env")]

        return [f for f in found if f is not None]

    def validate(self, out: Summary, source: LocalView) -> Validated[Summary]:
        return Validated(out)


class AiTaskJobTest(GateCase):
    def setUp(self):
        super().setUp()
        register_task(
            TaskSpec(
                name="readme_summary",
                permission="app.flow",
                build=ReadmeTask,
                source=lambda s: s.files,
            )
        )
        self.addCleanup(unregister_task, "readme_summary")
        self.project = self.client.post(
            "/api/v1/projects", json={"name": "Web"}, headers=self.h()
        ).json()
        self.app_row = self.client.post(
            f"/api/v1/projects/{self.project['id']}/apps",
            json={"url": self.url},
            headers=self.h(),
        ).json()
        self.files = Path(self.tmp_path / "files")
        self.files.mkdir()
        (self.files / "README.md").write_text("# Web\nThe web app.\n", encoding="utf-8")
        (self.files / ".env").write_text("TOKEN=hunter2hunter2\n", encoding="utf-8")
        self.fake = FakeProvider(answers=[{"text": "the web app"}, {"text": "again"}])

    def base(self) -> str:
        return f"/api/v1/projects/{self.project['id']}/apps/{self.app_row['id']}/ai"

    def enable(self, **body):
        saved = self.client.put(
            "/api/v1/settings/ai",
            json={"enabled": True, "api_key": KEY, **body},
            headers=self.h(),
        )
        assert saved.status_code == 200, saved.text

    def tasks(self) -> AiTasks:
        fake = self.fake

        class Factory(ProviderFactory):
            def for_organization(self, organization_id):
                return fake if super().for_organization(organization_id) else None

        @contextmanager
        def files(organization, app):
            yield LocalView(self.files, "main")

        return AiTasks(self.app.state.db, self.app.state.sealer, None, Factory, files)

    def payload(self) -> dict:
        from app.core.db.models import App

        with self.app.state.db.session() as s:
            app = s.get(App, self.app_row["id"])

            return {
                **payload_of(self.org["id"], app, "readme_summary", {}, self.user_id),
                "job_id": "job-1",
            }

    def test_starting_is_refused_while_ai_is_off(self):
        refused = self.client.post(
            f"{self.base()}/readme_summary", json={}, headers=self.h()
        )

        self.assertEqual(refused.status_code, 409)
        self.assertIn("AI is off", refused.json()["detail"])

    def test_an_unknown_task_is_not_found(self):
        self.enable()

        self.assertEqual(
            self.client.post(
                f"{self.base()}/nope", json={}, headers=self.h()
            ).status_code,
            404,
        )

    def test_the_job_without_opt_in_is_refused(self):
        with self.assertRaises(Forbidden):
            self.tasks().run(self.payload())

        self.assertEqual(self.fake.requests, [])

    def test_a_run_is_stored_counted_and_reused_without_a_second_call(self):
        self.enable()
        first = self.tasks().run(self.payload())

        self.assertEqual(first["value"], {"text": "the web app"})
        self.assertFalse(first["reused"])
        self.assertEqual(first["skipped"], [".env"])
        sent = "\n".join(i.content for i in self.fake.requests[0].inputs)
        self.assertIn("The web app.", sent)
        self.assertNotIn("hunter2", sent)

        again = self.tasks().run(self.payload())

        self.assertTrue(again["reused"])
        self.assertEqual(again["result_id"], first["result_id"])
        self.assertEqual(len(self.fake.requests), 1)
        usage = self.client.get("/api/v1/settings/ai", headers=self.h()).json()["usage"]
        self.assertEqual((usage["total"], usage["calls"]), (150, 1))

    def test_a_changed_input_or_model_is_asked_again(self):
        self.enable()
        self.tasks().run(self.payload())
        (self.files / "README.md").write_text("# Web\nChanged.\n", encoding="utf-8")
        self.tasks().run(self.payload())

        self.assertEqual(len(self.fake.requests), 2)

    def test_the_monthly_limit_refuses_before_any_call(self):
        self.enable(monthly_token_limit=100)

        with self.app.state.db.session() as s:
            AiStore(s, self.app.state.sealer).add_usage(self.org["id"], 100, 0)

        with self.assertRaises(Forbidden):
            self.tasks().run(self.payload())

        self.assertEqual(self.fake.requests, [])

    def test_the_routes_start_the_job_and_read_its_proposal(self):
        self.enable()
        started = self.client.post(
            f"{self.base()}/readme_summary", json={"params": {}}, headers=self.h()
        )

        self.assertEqual(started.status_code, 202, started.text)
        job_id = started.json()["job_id"]
        queued = self.client.get(
            f"{self.base()}/jobs/{job_id}", headers=self.h()
        ).json()
        self.assertEqual((queued["status"], queued["result"]), ("queued", None))

        result = self.tasks().run({**self.payload(), "job_id": job_id})
        JobQueue(self.app.state.db).finish(job_id, result)
        done = self.client.get(f"{self.base()}/jobs/{job_id}", headers=self.h()).json()

        self.assertEqual(done["status"], "done")
        self.assertEqual(done["task"], "readme_summary")
        self.assertEqual(done["result"]["value"], {"text": "the web app"})
        self.assertEqual(
            (done["result"]["provider"], done["result"]["model"]), ("fake", "fake-1")
        )
        self.assertEqual(
            self.client.get(f"{self.base()}/jobs/other", headers=self.h()).status_code,
            404,
        )

    def test_the_task_permission_is_checked(self):
        from app.core.db.models import Member

        self.enable()

        with self.app.state.db.session() as s:
            s.query(Member).update({"role": "viewer"})

        self.assertEqual(
            self.client.post(
                f"{self.base()}/readme_summary", json={}, headers=self.h()
            ).status_code,
            403,
        )

    def test_the_stored_result_names_task_prompt_and_model(self):
        from app.core.db.models import AiResult

        self.enable()
        self.tasks().run(self.payload())

        with self.app.state.db.session() as s:
            row = s.query(AiResult).one()
            self.assertEqual(
                (row.task, row.prompt_version, row.provider, row.model, row.job_id),
                ("readme_summary", "v1", "fake", "fake-1", "job-1"),
            )
            self.assertEqual(json.loads(row.output)["value"], {"text": "the web app"})
