"""live_task_step: the steps of a task's plan; live_log_line.step_id: the step a line belongs to

Revision ID: 0091
Revises: 0090
"""

import sqlalchemy as sa
from alembic import op

revision = "0091"
down_revision = "0090"
branch_labels = None
depends_on = None

SCHEMA = "live"


def _schema() -> str | None:
    return SCHEMA if op.get_bind().dialect.name == "postgresql" else None


def _serial() -> sa.types.TypeEngine:
    return sa.BigInteger().with_variant(sa.Integer(), "sqlite")


def _columns(table: str, schema: str | None) -> set[str]:
    inspector = sa.inspect(op.get_bind())

    return {c["name"] for c in inspector.get_columns(table, schema=schema)}


def upgrade() -> None:
    schema = _schema()
    prefix = f"{schema}." if schema else ""
    tables = sa.inspect(op.get_bind()).get_table_names(schema=schema)

    if "live_task_step" not in tables:
        op.create_table(
            "live_task_step",
            sa.Column("id", _serial(), primary_key=True, autoincrement=True),
            sa.Column("task_id", sa.String(length=36), nullable=False),
            sa.Column("app_name", sa.Text(), nullable=False),
            sa.Column("step_id", sa.String(length=64), nullable=False),
            sa.Column("title", sa.Text(), nullable=False),
            sa.Column("tool", sa.Text(), nullable=True),
            sa.Column("effect", sa.String(length=32), nullable=False),
            sa.Column("status", sa.String(length=16), nullable=False),
            sa.Column("output", sa.Text(), nullable=True),
            sa.Column("error", sa.Text(), nullable=True),
            sa.Column("at", sa.DateTime(), nullable=False),
            sa.ForeignKeyConstraint(
                ["task_id"], [f"{prefix}live_task.id"], ondelete="CASCADE"
            ),
            sa.UniqueConstraint(
                "task_id", "app_name", "step_id", name="uq_live_task_step"
            ),
            schema=schema,
        )

    if "step_id" not in _columns("live_log_line", schema):
        op.add_column(
            "live_log_line",
            sa.Column("step_id", sa.String(length=64), nullable=True),
            schema=schema,
        )


def downgrade() -> None:
    schema = _schema()

    if "step_id" in _columns("live_log_line", schema):
        with op.batch_alter_table("live_log_line", schema=schema) as batch:
            batch.drop_column("step_id")

    op.drop_table("live_task_step", schema=schema)
