"""Database the API owns: migrations from empty, adoption of a web-created schema, sessions, boot wiring."""

from __future__ import annotations

import os
import unittest
from datetime import datetime, timedelta, timezone
from unittest import mock

from sqlalchemy import column, inspect, select, table

from action_platform.testing.fixtures import TempCase

try:
    from fastapi.testclient import TestClient
except ImportError:
    TestClient = None

WEB_TABLES = {
    "user",
    "session",
    "account",
    "verification",
    "device_code",
    "organization",
    "member",
    "invitation",
    "team",
    "team_member",
    "project",
    "app",
    "source_host",
    "release",
    "pull_request",
    "template_source",
    "organization_setting",
    "api_token",
    "api_token_client",
}


GOVERNANCE_TABLES = (
    "approval_policy_set",
    "approval_policy",
    "approval_request",
    "approval_decision",
    "approval_event",
    "freeze",
)
GOVERNANCE_ROWS = (
    "INSERT INTO organization (id, name, slug, created_at) VALUES ('o1', 'Acme', 'acme', CURRENT_TIMESTAMP)",
    "INSERT INTO approval_policy_set (id, organization_id, email_approvers, no_self_approval, updated_at) VALUES ('s1', 'o1', true, true, CURRENT_TIMESTAMP)",
    "INSERT INTO approval_policy (id, set_id, action, enabled, required, roles, member_ids) VALUES ('p1', 's1', 'deploy', true, 1, '[]', '[]')",
    "INSERT INTO approval_request (id, organization_id, kind, action, title, status, agent, body, snapshot, policy, approvers, required, expires_at, created_at) VALUES ('r1', 'o1', 'team_membership', 'team_membership', 'Add', 'pending', false, '{}', '{}', '{}', '[]', 1, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)",
    "INSERT INTO approval_decision (id, request_id, user_id, decision, at) VALUES ('d1', 'r1', 'u1', 'approve', CURRENT_TIMESTAMP)",
    "INSERT INTO approval_event (id, organization_id, request_id, kind, payload, at) VALUES ('e1', 'o1', 'r1', 'approval.requested', '{}', CURRENT_TIMESTAMP)",
    "INSERT INTO \"freeze\" (id, organization_id, name, starts_at, ends_at, repeat, criticalities, app_ids, enabled, created_at, updated_at) VALUES ('f1', 'o1', 'Holidays', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP, 'none', '[]', '[]', true, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)",
)


class DatabaseTest(TempCase):
    def url(self, name: str = "ap.db") -> str:
        return f"sqlite:///{self.tmp_path / name}"

    def test_migrate_creates_every_table_and_reaches_head(self):
        from app.core.db import Database

        db = Database(self.url())
        self.assertEqual(db.migrate(), db.head_revision())
        self.assertTrue(
            WEB_TABLES
            | {
                "job",
                "ci_host",
                "ci_run",
                "deployment",
                "release_readiness",
                "job_log",
                "scope",
                "service_connection",
                "app_adoption",
                "worker",
            }
            <= set(inspect(db.engine).get_table_names())
        )
        self.assertEqual(db.migrate(), db.head_revision())

    def test_migrations_build_every_index_the_models_declare(self):
        from app.core.db import Base, Database

        db = Database(self.url())
        db.migrate()
        inspector = inspect(db.engine)
        tables = Base.metadata.sorted_tables

        declared = {(t.name, index.name) for t in tables for index in t.indexes}
        migrated = {
            (t.name, index["name"])
            for t in tables
            for index in inspector.get_indexes(t.name)
        }

        self.assertEqual(declared - migrated, set())

        with db.engine.connect() as connection:
            sql = connection.scalar(
                select(column("sql"))
                .select_from(table("sqlite_master"))
                .where(column("name") == "ix_job_claim_order")
            )

        self.assertIn("priority DESC", sql)

    def test_the_index_migration_downgrades_and_upgrades_again(self):
        from alembic import command
        from alembic.script import ScriptDirectory

        from app.core.db import Database

        db = Database(self.url())
        db.migrate()
        revision = next(
            r
            for r in ScriptDirectory.from_config(db.config()).walk_revisions()
            if r.path.endswith("_perf_indexes.py")
        )

        command.downgrade(db.config(), str(revision.down_revision))
        job = {i["name"] for i in inspect(db.engine).get_indexes("job")}
        self.assertIn("ix_job_claim", job)
        self.assertNotIn("ix_job_claim_order", job)
        self.assertNotIn("ix_job_app_kind_created", job)
        self.assertEqual(inspect(db.engine).get_indexes("project"), [])

        command.upgrade(db.config(), "head")
        job = {i["name"] for i in inspect(db.engine).get_indexes("job")}
        self.assertIn("ix_job_claim_order", job)
        self.assertNotIn("ix_job_claim", job)
        self.assertEqual(db.current_revision(), db.head_revision())

    def test_the_force_reason_migration_downgrades_and_upgrades_again(self):
        from alembic import command

        from app.core.db import Database

        db = Database(self.url())
        db.migrate()

        def columns() -> set[str]:
            return {c["name"] for c in inspect(db.engine).get_columns("deployment")}

        self.assertIn("force_reason", columns())
        command.downgrade(db.config(), "0055")
        self.assertNotIn("force_reason", columns())
        command.upgrade(db.config(), "head")
        self.assertIn("force_reason", columns())
        self.assertEqual(db.current_revision(), db.head_revision())

    def test_the_ci_run_job_migration_downgrades_and_upgrades_again(self):
        from alembic import command

        from app.core.db import Database

        db = Database(self.url())
        db.migrate()

        def uniques() -> list[list[str]]:
            return [
                list(u["column_names"])
                for u in inspect(db.engine).get_unique_constraints("ci_run")
            ]

        self.assertIn(["app_id", "source", "job", "number"], uniques())
        command.downgrade(db.config(), "0085")
        self.assertEqual(uniques(), [["app_id", "source", "number"]])
        command.upgrade(db.config(), "head")
        self.assertEqual(uniques(), [["app_id", "source", "job", "number"]])
        self.assertEqual(db.current_revision(), db.head_revision())

    def test_the_freeze_migration_downgrades_and_upgrades_again(self):
        from alembic import command

        from app.core.db import Database

        db = Database(self.url())
        db.migrate()

        def state() -> tuple[bool, bool]:
            inspector = inspect(db.engine)
            settings = {
                c["name"] for c in inspector.get_columns("organization_setting")
            }

            return "freeze" in inspector.get_table_names(), "timezone" in settings

        self.assertEqual(state(), (True, True))
        command.downgrade(db.config(), "0056")
        self.assertEqual(state(), (False, False))
        command.upgrade(db.config(), "head")
        self.assertEqual(state(), (True, True))
        self.assertEqual(db.current_revision(), db.head_revision())

    def test_the_approvals_migration_downgrades_and_upgrades_again(self):
        from alembic import command

        from app.core.db import Database

        db = Database(self.url())
        db.migrate()
        tables = {
            "approval_policy_set",
            "approval_policy",
            "approval_request",
            "approval_decision",
            "approval_event",
        }

        self.assertLessEqual(tables, set(inspect(db.engine).get_table_names()))
        command.downgrade(db.config(), "0057")
        self.assertEqual(tables & set(inspect(db.engine).get_table_names()), set())
        command.upgrade(db.config(), "head")
        self.assertLessEqual(tables, set(inspect(db.engine).get_table_names()))
        self.assertEqual(db.current_revision(), db.head_revision())

    def test_the_unbound_request_migration_downgrades_and_upgrades_again(self):
        from alembic import command
        from sqlalchemy import text

        from app.core.db import Database

        db = Database(self.url())
        db.migrate()

        def nullable() -> bool:
            columns = inspect(db.engine).get_columns("approval_request")

            return next(c for c in columns if c["name"] == "project_id")["nullable"]

        self.assertTrue(nullable())

        with db.engine.begin() as c:
            c.execute(
                text(
                    "INSERT INTO organization (id, name, slug, created_at) VALUES ('o1', 'Acme', 'acme', CURRENT_TIMESTAMP)"
                )
            )
            c.execute(
                text(
                    "INSERT INTO approval_request (id, organization_id, project_id, kind, action, title, status, agent, body, snapshot, policy, approvers, required, expires_at, created_at) VALUES ('r1', 'o1', NULL, 'team_membership', 'team_membership', 'Add', 'pending', 0, '{}', '{}', '{}', '[]', 1, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)"
                )
            )
            c.execute(
                text(
                    "INSERT INTO approval_event (id, organization_id, request_id, kind, payload, at) VALUES ('e1', 'o1', 'r1', 'approval.requested', '{}', CURRENT_TIMESTAMP)"
                )
            )

        command.downgrade(db.config(), "0058")
        self.assertFalse(nullable())

        with db.engine.begin() as c:
            self.assertEqual(
                c.execute(text("SELECT COUNT(*) FROM approval_request")).scalar(), 0
            )
            self.assertEqual(
                c.execute(text("SELECT COUNT(*) FROM approval_event")).scalar(), 0
            )

        command.upgrade(db.config(), "head")
        self.assertTrue(nullable())
        self.assertEqual(db.current_revision(), db.head_revision())

    def test_the_oauth_app_migration_copies_the_platform_apps_to_their_organizations(
        self,
    ):
        from alembic import command
        from sqlalchemy import text

        from app.core.db import Database

        db = Database(self.url())
        db.migrate()
        command.downgrade(db.config(), "0060")

        with db.engine.begin() as c:
            for id, slug, at in (
                ("o-old", "old", "2026-01-01 00:00:00"),
                ("o-gl", "gl", "2026-02-01 00:00:00"),
                ("o-gh", "gh", "2026-03-01 00:00:00"),
                ("o-none", "none", "2026-04-01 00:00:00"),
            ):
                c.execute(
                    text(
                        "INSERT INTO organization (id, name, slug, created_at) VALUES (:id, :slug, :slug, :at)"
                    ),
                    {"id": id, "slug": slug, "at": at},
                )

            for id, org, kind in (
                ("h-gh", "o-gh", "github"),
                ("h-gl", "o-gl", "gitlab"),
            ):
                c.execute(
                    text(
                        "INSERT INTO source_host (id, organization_id, kind, name, token_encrypted, auth_kind, created_at) VALUES (:id, :org, :kind, :kind, 't', 'oauth', CURRENT_TIMESTAMP)"
                    ),
                    {"id": id, "org": org, "kind": kind},
                )

            for provider, key in (
                ("github", "pem"),
                ("gitlab", None),
                ("bitbucket", None),
            ):
                c.execute(
                    text(
                        "INSERT INTO oauth_app (provider, client_id, client_secret_encrypted, app_id, private_key_encrypted, webhook_secret_encrypted, updated_at) VALUES (:p, :p, 'sealed', :app, :key, :hook, CURRENT_TIMESTAMP)"
                    ),
                    {
                        "p": provider,
                        "app": "77" if key else None,
                        "key": key,
                        "hook": "hook" if key else None,
                    },
                )

        command.upgrade(db.config(), "head")

        with db.engine.begin() as c:
            rows = c.execute(
                text(
                    "SELECT organization_id, provider, app_id, private_key_encrypted, webhook_secret_encrypted FROM oauth_app ORDER BY provider, organization_id"
                )
            ).all()

        self.assertEqual(
            [tuple(r) for r in rows],
            [
                ("o-old", "bitbucket", None, None, None),
                ("o-gh", "github", "77", "pem", "hook"),
                ("o-gl", "gitlab", None, None, None),
            ],
        )

        command.downgrade(db.config(), "0060")

        with db.engine.begin() as c:
            back = c.execute(
                text(
                    "SELECT provider, client_id, app_id, private_key_encrypted, webhook_secret_encrypted FROM oauth_app ORDER BY provider"
                )
            ).all()

        self.assertEqual(
            [tuple(r) for r in back],
            [
                ("bitbucket", "bitbucket", None, None, None),
                ("github", "github", "77", "pem", "hook"),
                ("gitlab", "gitlab", None, None, None),
            ],
        )
        command.upgrade(db.config(), "head")
        self.assertEqual(db.current_revision(), db.head_revision())

    def test_the_module_schemas_are_the_ones_the_models_declare(self):
        from app.core.db import Base
        from app.core.db.database import MODULE_SCHEMAS
        from app.modules.governance import models

        declared = {t.schema for t in Base.metadata.tables.values()} - {None}

        self.assertEqual(declared, set(MODULE_SCHEMAS))
        self.assertEqual(models.Freeze.__table__.schema, "governance")

    def test_the_governance_schema_migration_keeps_the_rows_both_ways(self):
        from alembic import command
        from sqlalchemy import text

        from app.core.db import Database
        from app.modules.governance.models import ApprovalRequest, Freeze

        db = Database(self.url())
        db.migrate()

        with db.engine.begin() as c:
            for statement in GOVERNANCE_ROWS:
                c.execute(text(statement))

        def rows() -> dict[str, int]:
            with db.engine.connect() as c:
                return {
                    t: c.execute(text(f'SELECT COUNT(*) FROM "{t}"')).scalar_one()
                    for t in GOVERNANCE_TABLES
                }

        self.assertEqual(rows(), dict.fromkeys(GOVERNANCE_TABLES, 1))
        command.downgrade(db.config(), "0059")
        self.assertEqual(rows(), dict.fromkeys(GOVERNANCE_TABLES, 1))
        command.upgrade(db.config(), "head")
        self.assertEqual(rows(), dict.fromkeys(GOVERNANCE_TABLES, 1))

        with db.session() as s:
            self.assertEqual(s.scalars(select(Freeze.name)).all(), ["Holidays"])
            self.assertEqual(s.scalars(select(ApprovalRequest.id)).all(), ["r1"])

    def test_the_audit_event_migration_downgrades_and_upgrades_again(self):
        from alembic import command

        from app.core.db import Database

        db = Database(self.url())
        db.migrate()

        def state() -> tuple[bool, set[str]]:
            inspector = inspect(db.engine)

            if "audit_event" not in inspector.get_table_names():
                return False, set()

            return True, {i["name"] for i in inspector.get_indexes("audit_event")}

        self.assertEqual(state(), (True, {"ix_audit_event_org_at"}))
        command.downgrade(db.config(), "0061")
        self.assertEqual(state(), (False, set()))
        command.upgrade(db.config(), "head")
        self.assertEqual(state(), (True, {"ix_audit_event_org_at"}))
        self.assertEqual(db.current_revision(), db.head_revision())

    def test_the_event_retention_index_downgrades_and_upgrades_keeping_the_rows(self):
        from alembic import command
        from sqlalchemy import text

        from app.core.db import Database

        db = Database(self.url())
        db.migrate()

        def indexes() -> set[str]:
            return {i["name"] for i in inspect(db.engine).get_indexes("platform_event")}

        with db.engine.begin() as conn:
            conn.execute(
                text(
                    "INSERT INTO organization (id, name, slug, created_at) "
                    "VALUES ('o1', 'Acme', 'acme', CURRENT_TIMESTAMP)"
                )
            )
            conn.execute(
                text(
                    "INSERT INTO platform_event "
                    "(organization_id, kind, subject_id, created_at) "
                    "VALUES ('o1', 'session.created', 's1', CURRENT_TIMESTAMP)"
                )
            )

        self.assertIn("ix_platform_event_created_at", indexes())
        command.downgrade(db.config(), "0083")
        self.assertNotIn("ix_platform_event_created_at", indexes())
        command.upgrade(db.config(), "head")
        self.assertIn("ix_platform_event_created_at", indexes())

        with db.engine.connect() as conn:
            self.assertEqual(
                conn.execute(text("SELECT subject_id FROM platform_event"))
                .scalars()
                .all(),
                ["s1"],
            )

        self.assertEqual(db.current_revision(), db.head_revision())

    def test_the_held_config_migration_downgrades_and_upgrades_again(self):
        from alembic import command
        from sqlalchemy import text

        from app.core.db import Database

        db = Database(self.url())
        db.migrate()

        def columns() -> set[str]:
            return {c["name"] for c in inspect(db.engine).get_columns("app_config")}

        with db.engine.begin() as conn:
            conn.execute(
                text(
                    "INSERT INTO app_config (registry_id, data, held, updated_at) "
                    "VALUES ('r1', '{}', '{\"scopes\": [\"prod\"]}', CURRENT_TIMESTAMP)"
                )
            )

        self.assertIn("held", columns())
        command.downgrade(db.config(), "0062")
        self.assertNotIn("held", columns())

        with db.engine.connect() as conn:
            self.assertEqual(
                conn.execute(text("SELECT registry_id FROM app_config"))
                .scalars()
                .all(),
                ["r1"],
            )

        command.upgrade(db.config(), "head")
        self.assertIn("held", columns())
        self.assertEqual(db.current_revision(), db.head_revision())

    def test_scopes_shipped_to_aws_keep_the_prefix_their_resources_carry(self):
        from alembic import command
        from sqlalchemy.orm import Session

        from app.core.db import Database
        from app.core.db.models import (
            AwsLegacyPrefix,
            Organization,
        )

        db = Database(self.url())
        command.upgrade(db.config(), "0054")

        def shipped(id: str, kind: str, stage: str | None, status: str) -> dict:
            return {
                "id": id,
                "app_id": "a1",
                "target": id,
                "kind": kind,
                "stage": stage,
                "version": "1.0.0",
                "status": status,
                "executor": "platform",
                "external_ref": id,
            }

        deployment = table(
            "deployment",
            *(
                column(name)
                for name in (
                    "id",
                    "app_id",
                    "target",
                    "kind",
                    "stage",
                    "version",
                    "status",
                    "executor",
                    "external_ref",
                )
            ),
        )

        with Session(db.engine) as s:
            s.add(Organization(id="o1", name="Acme", slug="acme"))
            s.flush()
            s.execute(
                table(
                    "project",
                    *(column(n) for n in ("id", "organization_id", "name", "slug")),
                ).insert(),
                [{"id": "p1", "organization_id": "o1", "name": "Web", "slug": "web"}],
            )
            s.execute(
                table(
                    "app",
                    *(column(n) for n in ("id", "project_id", "registry_id", "name")),
                ).insert(),
                [{"id": "a1", "project_id": "p1", "registry_id": "r1", "name": "demo"}],
            )
            s.execute(
                deployment.insert(),
                [
                    shipped("d1", "aws/lambda", "prod", "success"),
                    shipped("d2", "aws/amplify", "prod", "verified"),
                    shipped("d3", "aws/amplify", "dev", "unverified"),
                    shipped("d4", "aws/lambda", "test", "failure"),
                    shipped("d5", "dokploy", "staging", "success"),
                    shipped("d6", "aws/lambda", None, "success"),
                ],
            )
            s.commit()

        command.upgrade(db.config(), "head")

        with Session(db.engine) as s:
            found = {
                (row.app_id, row.stage, row.prefix)
                for row in s.scalars(select(AwsLegacyPrefix))
            }

        self.assertEqual(
            found,
            {("a1", "prod", "ap-acme-web-demo"), ("a1", "dev", "ap-acme-web-demo")},
        )

    def test_web_created_schema_is_adopted_not_recreated(self):
        from app.core.db import Base, Database
        from app.core.db.models import (
            AppConfig,
            CiHost,
            CiRun,
            Deployment,
            Draft,
            Job,
            OAuthApp,
            PluginOption,
            RegistryEntry,
            ServiceConnection,
            SigningKey,
        )

        db = Database(self.url())
        ours = {
            Job.__tablename__,
            RegistryEntry.__tablename__,
            OAuthApp.__tablename__,
            Draft.__tablename__,
            PluginOption.__tablename__,
            SigningKey.__tablename__,
            AppConfig.__tablename__,
            CiHost.__tablename__,
            CiRun.__tablename__,
            Deployment.__tablename__,
            ServiceConnection.__tablename__,
        }
        Base.metadata.create_all(
            db.engine,
            tables=[t for t in Base.metadata.sorted_tables if t.name not in ours],
        )
        self.assertTrue(db.adopted_from_web())
        self.assertEqual(db.migrate(), db.head_revision())
        self.assertIn("job", inspect(db.engine).get_table_names())
        self.assertFalse(db.adopted_from_web())

    def test_session_commits_and_cascades(self):
        from app.core.db import Database
        from app.core.db.models import App, Organization, Project

        db = Database(self.url())
        db.migrate()

        with db.session() as s:
            s.add(Organization(id="o1", name="Acme", slug="acme"))
            s.add(Project(id="p1", organization_id="o1", name="Web", slug="web"))
            s.add(App(id="a1", project_id="p1", registry_id="r1", name="site"))

        with db.session() as s:
            self.assertEqual(
                s.scalar(select(App.name).where(App.registry_id == "r1")), "site"
            )
            s.delete(s.get(Organization, "o1"))

        with db.session() as s:
            self.assertIsNone(s.get(App, "a1"))

    def test_session_rolls_back_on_error(self):
        from app.core.db import Database
        from app.core.db.models import Organization

        db = Database(self.url())
        db.migrate()

        with self.assertRaises(RuntimeError), db.session() as s:
            s.add(Organization(id="o1", name="Acme", slug="acme"))
            raise RuntimeError("boom")

        with db.session() as s:
            self.assertIsNone(s.get(Organization, "o1"))

    def test_job_dedupe_and_defaults(self):
        from sqlalchemy.exc import IntegrityError

        from app.core.db import Database
        from app.core.db.models import Job

        db = Database(self.url())
        db.migrate()

        with db.session() as s:
            s.add(Job(id="j1", kind="sync", app_id="a1", dedupe_key="a1"))

        with db.session() as s:
            job = s.get(Job, "j1")
            self.assertEqual(
                (job.status, job.attempts, job.payload), ("queued", 0, "{}")
            )
            self.assertLess(
                datetime.now(timezone.utc).replace(tzinfo=None) - job.run_after,
                timedelta(minutes=1),
            )

        with self.assertRaises(IntegrityError), db.session() as s:
            s.add(Job(id="j2", kind="sync", app_id="a1", dedupe_key="a1"))

    def test_url_normalization(self):
        from app.core.db import normalize_url

        self.assertEqual(
            normalize_url("postgres://u:p@h/db"), "postgresql+psycopg://u:p@h/db"
        )
        self.assertEqual(
            normalize_url("postgresql://u:p@h/db"), "postgresql+psycopg://u:p@h/db"
        )
        self.assertEqual(normalize_url("mysql://u:p@h/db"), "mysql+pymysql://u:p@h/db")
        self.assertEqual(normalize_url("sqlite:///x.db"), "sqlite:///x.db")

    def test_the_pool_follows_the_database_settings(self):
        from action_platform.runtime.options import DatabaseConfig
        from app.core.db import Database

        engine = Database(
            "postgres://u:p@db/ap",
            DatabaseConfig(pool_size=3, max_overflow=4, pool_recycle=600),
        ).engine

        self.assertEqual(
            (engine.pool.size(), engine.pool._max_overflow, engine.pool._recycle),
            (3, 4, 600),
        )

    def test_a_transaction_pooler_turns_prepared_statements_off(self):
        from action_platform.runtime.options import DatabaseConfig
        from app.core.db import database

        def connect_args(url: str, pgbouncer: bool | None = None) -> dict:
            with mock.patch.object(database, "create_engine") as create:
                database.Database(url, DatabaseConfig(pgbouncer=pgbouncer))

            return create.call_args.kwargs["connect_args"]

        off = {"prepare_threshold": None}

        self.assertEqual(connect_args("postgres://u:p@db:6432/ap"), off)
        self.assertEqual(connect_args("postgres://u:p@pgbouncer/ap"), off)
        self.assertEqual(connect_args("postgres://u:p@ap-pooler.internal/ap"), off)
        self.assertEqual(connect_args("postgres://u:p@db/ap", pgbouncer=True), off)
        self.assertEqual(connect_args("postgres://u:p@db/ap"), {})
        self.assertEqual(
            connect_args("postgres://u:p@pgbouncer:6432/ap", pgbouncer=False), {}
        )
        self.assertEqual(connect_args("mysql://u:p@db:6432/ap", pgbouncer=True), {})

    def test_empty_url_is_a_config_error(self):
        from action_platform.core.exception import ConfigError
        from app.core.db import Database

        with self.assertRaises(ConfigError):
            Database("")

    def test_without_auto_migrate_the_app_reports_readiness(self):
        from fastapi.testclient import TestClient

        from app.api.app import build
        from app.core.db import Database

        with mock.patch.dict("os.environ", {"AP_DATABASE_AUTO_MIGRATE": "0"}):
            behind = build(database_url=self.url(), auth_secret="s" * 32, token="t")
            before = TestClient(behind).get("/api/version").json()
            Database(self.url()).migrate()
            after = TestClient(behind).get("/api/version").json()

        self.assertEqual((before["ready"], before["database"]), (False, "behind"))
        self.assertEqual((after["ready"], after["database"]), (True, "up to date"))

    def test_the_migration_head_is_read_once_across_version_calls(self):
        from alembic.script import ScriptDirectory
        from fastapi.testclient import TestClient

        from app.api.app import build

        app = build(database_url=self.url(), auth_secret="s" * 32, token="t")
        client = TestClient(app)

        with mock.patch.object(
            ScriptDirectory, "from_config", wraps=ScriptDirectory.from_config
        ) as parsed:
            bodies = [client.get("/api/version").json() for _ in range(5)]
            app.state.db.migrate()

        self.assertLessEqual(parsed.call_count, 1)
        self.assertEqual(
            {(b["ready"], b["database"]) for b in bodies}, {(True, "up to date")}
        )


@unittest.skipUnless(TestClient, "fastapi is not installed")
class BootTest(TempCase):
    def setUp(self):
        super().setUp()
        self.setenv("AP_HOME", str(self.tmp_path / "home"))
        self.setenv("AP_ALLOW_UNAUTHENTICATED", "1")

    def test_build_migrates_when_url_given(self):
        from app.api.app import build

        app = build(database_url=f"sqlite:///{self.tmp_path / 'boot.db'}")
        self.assertEqual(app.state.db.current_revision(), app.state.db.head_revision())

    def test_build_without_url_refuses(self):
        from action_platform.core.exception import ConfigError
        from app.api.app import build

        with self.assertRaisesRegex(ConfigError, "AP_DATABASE_URL"):
            build(database_url="")


POSTGRES = os.environ.get("AP_TEST_POSTGRES_URL", "")


@unittest.skipUnless(POSTGRES, "AP_TEST_POSTGRES_URL names no throwaway database")
class PostgresSchemaTest(unittest.TestCase):
    def setUp(self):
        from sqlalchemy import text

        from app.core.db import Database

        self.db = Database(POSTGRES)
        self.addCleanup(self.db.dispose)

        with self.db.engine.begin() as c:
            c.execute(text("DROP SCHEMA IF EXISTS governance CASCADE"))
            c.execute(text("DROP SCHEMA public CASCADE"))
            c.execute(text("CREATE SCHEMA public"))

    def placed(self) -> dict[str, set[str]]:
        inspector = inspect(self.db.engine)

        return {
            schema: set(inspector.get_table_names(schema=schema))
            & set(GOVERNANCE_TABLES)
            for schema in ("public", "governance")
            if schema in inspector.get_schema_names()
        }

    def counts(self, schema: str) -> dict[str, int]:
        from sqlalchemy import text

        with self.db.engine.connect() as c:
            return {
                t: c.execute(text(f'SELECT COUNT(*) FROM {schema}."{t}"')).scalar_one()
                for t in GOVERNANCE_TABLES
            }

    def test_the_governance_tables_move_and_come_back_with_their_rows(self):
        from alembic import command
        from sqlalchemy import text

        from app.core.db import Base
        from app.modules.governance.models import ApprovalEvent, Freeze

        command.upgrade(self.db.config(), "0059")

        with self.db.engine.begin() as c:
            for statement in GOVERNANCE_ROWS:
                c.execute(text(statement))

        command.upgrade(self.db.config(), "head")
        self.assertEqual(
            self.placed(), {"public": set(), "governance": set(GOVERNANCE_TABLES)}
        )
        self.assertEqual(self.counts("governance"), dict.fromkeys(GOVERNANCE_TABLES, 1))

        inspector = inspect(self.db.engine)

        for model in Base.metadata.sorted_tables:
            if model.schema == "governance":
                self.assertEqual(
                    {
                        i["name"]
                        for i in inspector.get_indexes(model.name, "governance")
                        if not i.get("duplicates_constraint")
                    },
                    {i.name for i in model.indexes},
                )

        targets = {
            (fk["referred_schema"], fk["referred_table"])
            for t in GOVERNANCE_TABLES
            for fk in inspector.get_foreign_keys(t, "governance")
        }
        self.assertLessEqual(
            {
                (None, "organization"),
                (None, "project"),
                (None, "app"),
                (None, "user"),
                ("governance", "approval_request"),
                ("governance", "approval_policy_set"),
            },
            targets,
        )

        with self.db.session() as s:
            self.assertEqual(s.scalars(select(Freeze.name)).all(), ["Holidays"])
            self.assertEqual(s.scalars(select(ApprovalEvent.id)).all(), ["e1"])

        command.downgrade(self.db.config(), "0059")
        self.assertEqual(self.placed(), {"public": set(GOVERNANCE_TABLES)})
        self.assertEqual(self.counts("public"), dict.fromkeys(GOVERNANCE_TABLES, 1))

        command.upgrade(self.db.config(), "head")

        with self.db.engine.begin() as c:
            c.execute(text("DELETE FROM organization WHERE id = 'o1'"))

        self.assertEqual(self.counts("governance"), dict.fromkeys(GOVERNANCE_TABLES, 0))


class MigrationChainTest(unittest.TestCase):
    def test_the_migrations_have_a_single_head(self):
        from alembic.config import Config
        from alembic.script import ScriptDirectory

        from app.core.db.database import MIGRATIONS

        config = Config()
        config.set_main_option("script_location", str(MIGRATIONS))

        self.assertEqual(len(ScriptDirectory.from_config(config).get_heads()), 1)
