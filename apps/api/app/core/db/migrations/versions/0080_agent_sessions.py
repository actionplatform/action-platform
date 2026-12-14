"""agent_session: the coding agents people run on their own machines, one row per run on one app, in the agents schema on PostgreSQL

Revision ID: 0080
Revises: 0079
"""

import sqlalchemy as sa
from alembic import op

revision = "0080"
down_revision = "0079"
branch_labels = None
depends_on = None

SCHEMA = "agents"
TABLE = "agent_session"


def _schema() -> str | None:
    return SCHEMA if op.get_bind().dialect.name == "postgresql" else None


def upgrade() -> None:
    schema = _schema()

    if schema is not None:
        op.execute(f"CREATE SCHEMA IF NOT EXISTS {schema}")

    if sa.inspect(op.get_bind()).has_table(TABLE, schema=schema):
        return

    key = sa.String(length=36)
    short = sa.String(length=255)
    op.create_table(
        TABLE,
        sa.Column("id", key, nullable=False),
        sa.Column("organization_id", key, nullable=False),
        sa.Column("project_id", key, nullable=False),
        sa.Column("app_id", key, nullable=False),
        sa.Column("actor_id", key, nullable=True),
        sa.Column("actor_name", short, nullable=True),
        sa.Column("provider", sa.String(length=64), nullable=False),
        sa.Column("model", short, nullable=True),
        sa.Column("issue", short, nullable=True),
        sa.Column("branch", short, nullable=True),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("summary", sa.Text(), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()
        ),
        sa.Column(
            "updated_at", sa.DateTime(), nullable=False, server_default=sa.func.now()
        ),
        sa.Column("closed_at", sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(
            ["organization_id"], ["organization.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(["project_id"], ["project.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["app_id"], ["app.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        schema=schema,
    )
    op.create_index(
        "ix_agent_session_app", TABLE, ["app_id", "created_at"], schema=schema
    )
    op.create_index(
        "ix_agent_session_organization", TABLE, ["organization_id"], schema=schema
    )


def downgrade() -> None:
    schema = _schema()
    op.drop_table(TABLE, schema=schema)

    if schema is not None:
        op.execute(f"DROP SCHEMA IF EXISTS {schema}")
