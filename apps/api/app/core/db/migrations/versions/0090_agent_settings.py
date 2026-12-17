"""agent_project_setting: who sees a project's agent sessions

Revision ID: 0090
Revises: 0089
"""

import sqlalchemy as sa
from alembic import op

revision = "0090"
down_revision = "0089"
branch_labels = None
depends_on = None

SCHEMA = "agents"
TABLE = "agent_project_setting"


def _schema() -> str | None:
    return SCHEMA if op.get_bind().dialect.name == "postgresql" else None


def upgrade() -> None:
    schema = _schema()

    if sa.inspect(op.get_bind()).has_table(TABLE, schema=schema):
        return

    key = sa.String(length=36)
    op.create_table(
        TABLE,
        sa.Column("project_id", key, nullable=False),
        sa.Column("organization_id", key, nullable=False),
        sa.Column("visibility", sa.String(length=16), nullable=False),
        sa.Column("updated_by", key, nullable=True),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("project_id"),
        schema=schema,
    )


def downgrade() -> None:
    schema = _schema()

    if sa.inspect(op.get_bind()).has_table(TABLE, schema=schema):
        op.drop_table(TABLE, schema=schema)
