"""platform_event: what changed in an organization, replayed by the event stream from its ids, in the events schema on PostgreSQL

Revision ID: 0083
Revises: 0082
"""

import sqlalchemy as sa
from alembic import op

revision = "0083"
down_revision = "0082"
branch_labels = None
depends_on = None

SCHEMA = "events"
TABLE = "platform_event"


def _schema() -> str | None:
    return SCHEMA if op.get_bind().dialect.name == "postgresql" else None


def upgrade() -> None:
    schema = _schema()

    if schema is not None:
        op.execute(f"CREATE SCHEMA IF NOT EXISTS {schema}")

    if sa.inspect(op.get_bind()).has_table(TABLE, schema=schema):
        return

    key = sa.String(length=36)
    op.create_table(
        TABLE,
        sa.Column(
            "id",
            sa.BigInteger().with_variant(sa.Integer(), "sqlite"),
            primary_key=True,
            autoincrement=True,
        ),
        sa.Column("organization_id", key, nullable=False),
        sa.Column("project_id", key, nullable=True),
        sa.Column("app_id", key, nullable=True),
        sa.Column("kind", sa.String(length=48), nullable=False),
        sa.Column("subject_id", key, nullable=False),
        sa.Column("status", sa.String(length=32), nullable=True),
        sa.Column("title", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(
            ["organization_id"], ["organization.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(["project_id"], ["project.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["app_id"], ["app.id"], ondelete="CASCADE"),
        schema=schema,
    )
    op.create_index(
        "ix_platform_event_organization",
        TABLE,
        ["organization_id", "id"],
        schema=schema,
    )


def downgrade() -> None:
    schema = _schema()
    op.drop_table(TABLE, schema=schema)

    if schema is not None:
        op.execute(f"DROP SCHEMA IF EXISTS {schema}")
