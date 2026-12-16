"""live_*: Action Studio's tasks, routines and machines as the live module reads and streams them, in the live schema on PostgreSQL; organization_setting.live_retention_days

Revision ID: 0089
Revises: 0088
"""

import sqlalchemy as sa
from alembic import op

revision = "0089"
down_revision = "0088"
branch_labels = None
depends_on = None

SCHEMA = "live"
TABLES = (
    "live_log_line",
    "live_task_stage",
    "live_task",
    "live_routine_run",
    "live_routine",
    "live_event",
    "live_machine",
    "live_project_setting",
)


def _schema() -> str | None:
    return SCHEMA if op.get_bind().dialect.name == "postgresql" else None


def _serial() -> sa.types.TypeEngine:
    return sa.BigInteger().with_variant(sa.Integer(), "sqlite")


def _columns(table: str) -> set[str]:
    return {c["name"] for c in sa.inspect(op.get_bind()).get_columns(table)}


def _machine(schema: str | None, key: sa.String) -> None:
    op.create_table(
        "live_machine",
        sa.Column("id", key, nullable=False),
        sa.Column("organization_id", key, nullable=False),
        sa.Column("person_id", key, nullable=False),
        sa.Column("machine_id", sa.String(length=64), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("os", sa.String(length=32), nullable=False),
        sa.Column("studio_version", sa.String(length=32), nullable=False),
        sa.Column("last_seen_at", sa.DateTime(), nullable=False),
        sa.Column("last_seq", _serial(), nullable=False),
        sa.Column("running_tasks", sa.Integer(), nullable=False),
        sa.Column("active_routines", sa.Integer(), nullable=False),
        sa.Column("online", sa.Boolean(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "organization_id", "machine_id", name="uq_live_machine_organization"
        ),
        schema=schema,
    )


def _tasks(schema: str | None, key: sa.String) -> None:
    prefix = f"{schema}." if schema else ""
    op.create_table(
        "live_task",
        sa.Column("id", key, nullable=False),
        sa.Column("organization_id", key, nullable=False),
        sa.Column("project_id", key, nullable=False),
        sa.Column("app_name", sa.Text(), nullable=False),
        sa.Column("machine_id", sa.String(length=64), nullable=False),
        sa.Column("task_id", sa.String(length=64), nullable=False),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("source_kind", sa.String(length=16), nullable=False),
        sa.Column("routine_key", sa.String(length=64), nullable=True),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("stage", sa.String(length=32), nullable=True),
        sa.Column("issue_url", sa.Text(), nullable=True),
        sa.Column("pull_request_url", sa.Text(), nullable=True),
        sa.Column("person_id", key, nullable=False),
        sa.Column("started_at", sa.DateTime(), nullable=False),
        sa.Column("finished_at", sa.DateTime(), nullable=True),
        sa.Column("summary", sa.Text(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "organization_id", "machine_id", "task_id", name="uq_live_task_machine"
        ),
        schema=schema,
    )
    op.create_index(
        "ix_live_task_project_status_started",
        "live_task",
        ["project_id", "status", sa.desc(sa.column("started_at"))],
        schema=schema,
    )
    op.create_index(
        "ix_live_task_organization_started",
        "live_task",
        ["organization_id", "started_at"],
        schema=schema,
    )
    op.create_table(
        "live_task_stage",
        sa.Column("id", _serial(), primary_key=True, autoincrement=True),
        sa.Column("task_id", key, nullable=False),
        sa.Column("stage", sa.String(length=32), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(
            ["task_id"], [f"{prefix}live_task.id"], ondelete="CASCADE"
        ),
        schema=schema,
    )
    op.create_index(
        "ix_live_task_stage_task", "live_task_stage", ["task_id", "id"], schema=schema
    )
    op.create_table(
        "live_log_line",
        sa.Column("task_id", key, nullable=False),
        sa.Column("line_no", sa.Integer(), nullable=False),
        sa.Column("at", sa.DateTime(), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.ForeignKeyConstraint(
            ["task_id"], [f"{prefix}live_task.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("task_id", "line_no"),
        schema=schema,
    )


def _routines(schema: str | None, key: sa.String) -> None:
    prefix = f"{schema}." if schema else ""
    op.create_table(
        "live_routine",
        sa.Column("id", key, nullable=False),
        sa.Column("organization_id", key, nullable=False),
        sa.Column("project_id", key, nullable=False),
        sa.Column("machine_id", sa.String(length=64), nullable=False),
        sa.Column("routine_id", sa.String(length=64), nullable=False),
        sa.Column("person_id", key, nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("schedule_label", sa.Text(), nullable=False),
        sa.Column("cron", sa.String(length=128), nullable=False),
        sa.Column("state", sa.String(length=16), nullable=False),
        sa.Column("autonomy", sa.String(length=16), nullable=False),
        sa.Column("app_names", sa.Text(), nullable=False),
        sa.Column("skill_names", sa.Text(), nullable=False),
        sa.Column("next_run_at", sa.DateTime(), nullable=True),
        sa.Column("last_run_at", sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "organization_id",
            "machine_id",
            "routine_id",
            name="uq_live_routine_machine",
        ),
        schema=schema,
    )
    op.create_index(
        "ix_live_routine_project", "live_routine", ["project_id"], schema=schema
    )
    op.create_table(
        "live_routine_run",
        sa.Column("id", _serial(), primary_key=True, autoincrement=True),
        sa.Column("routine_id", key, nullable=False),
        sa.Column("run_id", sa.String(length=64), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("task_ids", sa.Text(), nullable=False),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(
            ["routine_id"], [f"{prefix}live_routine.id"], ondelete="CASCADE"
        ),
        schema=schema,
    )
    op.create_index(
        "ix_live_routine_run_routine",
        "live_routine_run",
        ["routine_id", "id"],
        schema=schema,
    )


def _events(schema: str | None, key: sa.String) -> None:
    op.create_table(
        "live_event",
        sa.Column("id", _serial(), primary_key=True, autoincrement=True),
        sa.Column("organization_id", key, nullable=False),
        sa.Column("project_id", key, nullable=True),
        sa.Column("person_id", key, nullable=True),
        sa.Column("machine_id", sa.String(length=64), nullable=True),
        sa.Column("type", sa.String(length=32), nullable=False),
        sa.Column("ref", sa.String(length=64), nullable=False),
        sa.Column("payload", sa.Text(), nullable=False),
        sa.Column("at", sa.DateTime(), nullable=False),
        schema=schema,
    )
    op.create_index(
        "ix_live_event_organization",
        "live_event",
        ["organization_id", "id"],
        schema=schema,
    )
    op.create_index("ix_live_event_at", "live_event", ["at"], schema=schema)
    op.create_table(
        "live_project_setting",
        sa.Column("project_id", key, nullable=False),
        sa.Column("organization_id", key, nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False),
        sa.Column("audience", sa.String(length=16), nullable=False),
        sa.Column("detail", sa.String(length=16), nullable=False),
        sa.Column("updated_by", key, nullable=True),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("project_id"),
        schema=schema,
    )


def upgrade() -> None:
    schema = _schema()

    if schema is not None:
        op.execute(f"CREATE SCHEMA IF NOT EXISTS {schema}")

    if "live_retention_days" not in _columns("organization_setting"):
        with op.batch_alter_table("organization_setting") as batch:
            batch.add_column(
                sa.Column("live_retention_days", sa.Integer(), nullable=True)
            )

    if sa.inspect(op.get_bind()).has_table("live_machine", schema=schema):
        return

    key = sa.String(length=36)
    _machine(schema, key)
    _tasks(schema, key)
    _routines(schema, key)
    _events(schema, key)


def downgrade() -> None:
    schema = _schema()
    inspector = sa.inspect(op.get_bind())

    for table in TABLES:
        if inspector.has_table(table, schema=schema):
            op.drop_table(table, schema=schema)

    if "live_retention_days" in _columns("organization_setting"):
        with op.batch_alter_table("organization_setting") as batch:
            batch.drop_column("live_retention_days")

    if schema is not None:
        op.execute(f"DROP SCHEMA IF EXISTS {schema}")
