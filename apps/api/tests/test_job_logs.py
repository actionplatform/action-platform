"""Job logs: every line masked before it is stored — known secret shapes, and the organization's sealed values verbatim."""

from __future__ import annotations

import json
from unittest import mock

from action_platform.runtime.logging import emit
from action_platform.testing.fixtures import TempCase
from tests.support import migrated_url

GITHUB = "ghp_" + "A" * 36
AWS = "AKIA" + "B" * 16
JWT = "eyJ" + "a" * 20 + "." + "b" * 20 + "." + "c" * 20
BEARER = "s3cr3t-bearer-value"
SEALED = "plugin-sealed-0123456789"
HOST = "host-token-0123456789"
CONNECTION = "sentry-token-0123456789"
CI = "jenkins-token-0123456789"
PLATFORM_SECRET = "platform-sealed-0123456789"
OTHER_ORG = "other-org-sealed-0123456789"


class JobLogsCase(TempCase):
    def setUp(self):
        super().setUp()
        from app.core.auth.crypto import Sealer
        from app.core.auth.secrets import Secrets
        from app.core.db import Database
        from app.services.jobs import JobQueue

        self.secrets = Secrets("x" * 48)
        self.sealer = Sealer(self.secrets)
        self.db = Database(migrated_url(self.tmp_path / "logs.db"))
        self.queue = JobQueue(self.db)

    def sealed(self, value: object) -> str:
        return json.dumps({"$sealed": self.sealer.seal(json.dumps(value))})

    def seed(self) -> None:
        from app.core.db.models import (
            CiHost,
            Organization,
            PluginOption,
            ServiceConnection,
            SourceHost,
        )

        with self.db.session() as s:
            s.add_all(
                [
                    Organization(id="o1", name="One", slug="one"),
                    Organization(id="o2", name="Two", slug="two"),
                ]
            )
            s.flush()
            s.add_all(
                [
                    PluginOption(
                        organization_id="o1",
                        plugin="aws-lambda",
                        key="secret_key",
                        value=self.sealed(SEALED),
                    ),
                    PluginOption(
                        organization_id="o1",
                        plugin="aws-lambda",
                        key="region",
                        value=json.dumps("eu-west-1-region"),
                    ),
                    PluginOption(
                        organization_id="",
                        plugin="sentry",
                        key="token",
                        value=self.sealed(PLATFORM_SECRET),
                    ),
                    PluginOption(
                        organization_id="o2",
                        plugin="aws-lambda",
                        key="secret_key",
                        value=self.sealed(OTHER_ORG),
                    ),
                    SourceHost(
                        id="h1",
                        organization_id="o1",
                        kind="github",
                        name="GitHub",
                        token_encrypted=self.sealer.seal(HOST),
                    ),
                    ServiceConnection(
                        id="c1",
                        organization_id="o1",
                        kind="sentry",
                        token_encrypted=self.sealer.seal(CONNECTION),
                    ),
                    CiHost(
                        id="ci1",
                        organization_id="o1",
                        kind="jenkins",
                        name="Jenkins",
                        base_url="https://ci.example.com",
                        token_encrypted=self.sealer.seal(CI),
                    ),
                ]
            )
            s.commit()

    def stored(self, job_id: str) -> list[str]:
        from app.repositories.jobs import JobLogStore

        with self.db.session() as s:
            return [r.line for r in JobLogStore(s).after(job_id, 0, 100)]


class RecorderMasksShapesTest(JobLogsCase):
    def test_known_secret_shapes_are_stored_masked(self):
        from app.services.jobs.logs import JobLogs

        job = self.queue.enqueue("deploy", {}, organization_id="o1")

        with JobLogs(self.db).record(job.id):
            emit(f"cloning https://x:{GITHUB}@github.com/o/r.git")
            emit(f"aws key {AWS}")
            emit(f"token {JWT}")
            emit(f"Authorization: Bearer {BEARER}")
            emit("plain line")

        lines = self.stored(job.id)
        joined = "\n".join(lines)

        for secret in (GITHUB, AWS, JWT, BEARER):
            self.assertNotIn(secret, joined)

        self.assertEqual(lines[-1], "plain line")
        self.assertEqual(joined.count("****"), 4)

    def test_known_values_are_masked_verbatim_longest_first(self):
        from app.services.jobs.logs import JobLogs

        job = self.queue.enqueue("deploy", {}, organization_id="o1")

        with JobLogs(self.db).record(job.id, {"abcdefgh", "abcdefgh-longer"}):
            emit("value abcdefgh-longer and abcdefgh")

        self.assertEqual(self.stored(job.id), ["value **** and ****"])

    def test_a_secret_cut_by_the_line_cap_is_masked_before_the_cut(self):
        from app.services.jobs.logs import MAX_LINE, JobLogs

        job = self.queue.enqueue("deploy", {}, organization_id="o1")

        with JobLogs(self.db).record(job.id):
            emit("x" * (MAX_LINE - 11) + " " + GITHUB)

        (line,) = self.stored(job.id)
        self.assertNotIn(GITHUB[:10], line)

    def test_rows_stored_before_masking_are_served_masked(self):
        from app.core.db.models import JobLog
        from app.core.shared.clock import now
        from app.services.jobs.logs import JobLogs

        job = self.queue.enqueue("deploy", {}, organization_id="o1")

        with self.db.session() as s:
            s.add(JobLog(job_id=job.id, seq=0, line=f"old {GITHUB}", at=now()))
            s.commit()

        logs = JobLogs(self.db)
        view = JobLogs.view(self.queue.get(job.id), logs.after(job.id))

        self.assertEqual(view["lines"][0]["line"], "old ****")


class OrganizationSecretsTest(JobLogsCase):
    def test_every_sealed_value_of_the_organization_and_the_platform(self):
        from app.services.integrations.secrets import organization_secrets

        self.seed()

        found = organization_secrets(self.db, self.sealer, "o1")

        self.assertEqual(found, {SEALED, PLATFORM_SECRET, HOST, CONNECTION, CI})

    def test_another_organization_reads_only_its_own_and_the_platform(self):
        from app.services.integrations.secrets import organization_secrets

        self.seed()

        self.assertEqual(
            organization_secrets(self.db, self.sealer, "o2"),
            {OTHER_ORG, PLATFORM_SECRET},
        )
        self.assertEqual(
            organization_secrets(self.db, self.sealer, ""), {PLATFORM_SECRET}
        )

    def test_nothing_without_a_sealer_and_short_values_left_out(self):
        from app.core.db.models import PluginOption
        from app.services.integrations.secrets import organization_secrets

        self.seed()

        with self.db.session() as s:
            s.add(
                PluginOption(
                    organization_id="o1",
                    plugin="tiny",
                    key="pin",
                    value=self.sealed("1234"),
                )
            )
            s.commit()

        self.assertEqual(organization_secrets(self.db, None, "o1"), frozenset())
        self.assertNotIn("1234", organization_secrets(self.db, self.sealer, "o1"))


class WorkerMasksSealedValuesTest(JobLogsCase):
    def test_a_job_line_with_a_sealed_option_value_is_stored_masked(self):
        from app.services.jobs.worker import Worker

        self.seed()
        worker = Worker(self.db, self.secrets, "w", registry=mock.Mock())
        job = self.queue.enqueue("deploy", {}, organization_id="o1")

        def handler(payload):
            emit(f"export SECRET_KEY={SEALED}")
            emit(f"git push with {HOST}")
            emit(f"other org {OTHER_ORG}")

            return {}

        worker._run(job, handler, {})

        joined = "\n".join(self.stored(job.id))

        self.assertNotIn(SEALED, joined)
        self.assertNotIn(HOST, joined)
        self.assertIn("export SECRET_KEY=****", joined)
        self.assertIn(OTHER_ORG, joined)

    def test_a_job_still_runs_and_masks_shapes_when_the_secrets_cannot_be_read(self):
        from app.services.jobs.worker import Worker

        worker = Worker(self.db, self.secrets, "w", registry=mock.Mock())
        job = self.queue.enqueue("deploy", {}, organization_id="o1")

        def handler(payload):
            emit(f"token {GITHUB}")

            return {}

        with mock.patch(
            "app.services.jobs.worker.organization_secrets",
            side_effect=RuntimeError("down"),
        ):
            worker._run(job, handler, {})

        self.assertNotIn(GITHUB, "\n".join(self.stored(job.id)))
        self.assertEqual(self.queue.get(job.id).status, "done")


class WorkerLogsEveryFinishTest(JobLogsCase):
    def test_a_job_of_a_kind_without_handler_fails_with_its_reason_in_the_log(self):
        from app.services.jobs.worker import Worker

        worker = Worker(self.db, self.secrets, "w", registry=mock.Mock())
        worker.handlers = {}
        job = self.queue.enqueue("unknown-kind", {}, organization_id="o1")

        worker.handle(job)

        self.assertEqual(self.queue.get(job.id).status, "failed")
        self.assertIn("no handler for unknown-kind", "\n".join(self.stored(job.id)))
