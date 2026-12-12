"""runtime_token: the tokens an application presents to read its secrets in one scope, kept as a SHA-256 digest, in the services schema on PostgreSQL

Revision ID: 0071
Revises: 0070
"""

import sqlalchemy as sa
from alembic import op

revision = "0071"
down_revision = "0070"
branch_labels = None
depends_on = None

SCHEMA = "services"


def _schema() -> str | None:
    return SCHEMA if op.get_bind().dialect.name == "postgresql" else None


def upgrade() -> None:
    schema = _schema()

    if sa.inspect(op.get_bind()).has_table("runtime_token", schema=schema):
        return

    key = sa.String(length=36)
    short = sa.String(length=255)

    op.create_table(
        "runtime_token",
        sa.Column("id", key, nullable=False),
        sa.Column("organization_id", key, nullable=False),
        sa.Column("app_id", key, nullable=False),
        sa.Column("scope", short, nullable=False),
        sa.Column("name", short, nullable=False),
        sa.Column("prefix", sa.String(length=16), nullable=False),
        sa.Column("digest", sa.String(length=64), nullable=False),
        sa.Column("created_by", key, nullable=True),
        sa.Column(
            "created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()
        ),
        sa.Column("last_used_at", sa.DateTime(), nullable=True),
        sa.Column("revoked_at", sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(
            ["organization_id"], ["organization.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(["app_id"], ["app.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        schema=schema,
    )
    op.create_index("ix_runtime_token_app", "runtime_token", ["app_id"], schema=schema)
    op.create_index(
        "ix_runtime_token_digest",
        "runtime_token",
        ["digest"],
        unique=True,
        schema=schema,
    )


def downgrade() -> None:
    op.drop_table("runtime_token", schema=_schema())
