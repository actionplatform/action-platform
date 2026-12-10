"""context_entry: Markdown notes kept on one project or one app, in the context schema on PostgreSQL

Revision ID: 0066
Revises: 0065
"""

import sqlalchemy as sa
from alembic import op

revision = "0066"
down_revision = "0065"
branch_labels = None
depends_on = None

SCHEMA = "context"
TABLE = "context_entry"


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
        sa.Column("id", key, nullable=False),
        sa.Column("organization_id", key, nullable=False),
        sa.Column("project_id", key, nullable=True),
        sa.Column("app_id", key, nullable=True),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("tags", sa.Text(), nullable=False),
        sa.Column("created_by", key, nullable=True),
        sa.Column("updated_by", key, nullable=True),
        sa.Column(
            "created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()
        ),
        sa.Column(
            "updated_at", sa.DateTime(), nullable=False, server_default=sa.func.now()
        ),
        sa.CheckConstraint(
            "(project_id IS NULL) <> (app_id IS NULL)", name="ck_context_entry_owner"
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"], ["organization.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(["project_id"], ["project.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["app_id"], ["app.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        schema=schema,
    )

    for name, column in (
        ("ix_context_entry_project", "project_id"),
        ("ix_context_entry_app", "app_id"),
        ("ix_context_entry_organization", "organization_id"),
    ):
        op.create_index(name, TABLE, [column], schema=schema)


def downgrade() -> None:
    schema = _schema()
    op.drop_table(TABLE, schema=schema)

    if schema is not None:
        op.execute(f"DROP SCHEMA IF EXISTS {schema}")
