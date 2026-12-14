"""agent_session_event: what an agent session did on its app (branches, commits, pushes, pull requests, CI runs, test results, notes), in the agents schema on PostgreSQL

Revision ID: 0081
Revises: 0080
"""

import sqlalchemy as sa
from alembic import op

revision = "0081"
down_revision = "0080"
branch_labels = None
depends_on = None

SCHEMA = "agents"
TABLE = "agent_session_event"


def _schema() -> str | None:
    return SCHEMA if op.get_bind().dialect.name == "postgresql" else None


def upgrade() -> None:
    schema = _schema()

    if sa.inspect(op.get_bind()).has_table(TABLE, schema=schema):
        return

    key = sa.String(length=36)
    prefix = f"{schema}." if schema else ""
    op.create_table(
        TABLE,
        sa.Column("id", key, nullable=False),
        sa.Column("session_id", key, nullable=False),
        sa.Column("app_id", key, nullable=False),
        sa.Column("actor_id", key, nullable=True),
        sa.Column("kind", sa.String(length=32), nullable=False),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=True),
        sa.Column("detail", sa.Text(), nullable=True),
        sa.Column("url", sa.String(length=255), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()
        ),
        sa.ForeignKeyConstraint(
            ["session_id"], [f"{prefix}agent_session.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(["app_id"], ["app.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        schema=schema,
    )
    op.create_index(
        "ix_agent_session_event_session",
        TABLE,
        ["session_id", "created_at"],
        schema=schema,
    )
    op.create_index(
        "ix_agent_session_event_app", TABLE, ["app_id", "created_at"], schema=schema
    )


def downgrade() -> None:
    op.drop_table(TABLE, schema=_schema())
