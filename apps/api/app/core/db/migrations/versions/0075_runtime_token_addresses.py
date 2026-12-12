"""runtime_token.last_address and runtime_token_address: where each runtime token was last read from, and every address it was ever read from

Revision ID: 0075
Revises: 0074
"""

import sqlalchemy as sa
from alembic import op

revision = "0075"
down_revision = "0074"
branch_labels = None
depends_on = None

SCHEMA = "services"


def _schema() -> str | None:
    return SCHEMA if op.get_bind().dialect.name == "postgresql" else None


def upgrade() -> None:
    schema = _schema()
    inspector = sa.inspect(op.get_bind())
    columns = {c["name"] for c in inspector.get_columns("runtime_token", schema=schema)}

    if "last_address" not in columns:
        with op.batch_alter_table("runtime_token", schema=schema) as batch:
            batch.add_column(
                sa.Column("last_address", sa.String(length=64), nullable=True)
            )

    if inspector.has_table("runtime_token_address", schema=schema):
        return

    op.create_table(
        "runtime_token_address",
        sa.Column("token_id", sa.String(length=36), nullable=False),
        sa.Column("address", sa.String(length=64), nullable=False),
        sa.Column("first_seen_at", sa.DateTime(), nullable=False),
        sa.Column("last_seen_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(
            ["token_id"],
            [f"{schema}.runtime_token.id" if schema else "runtime_token.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("token_id", "address"),
        schema=schema,
    )


def downgrade() -> None:
    schema = _schema()
    op.drop_table("runtime_token_address", schema=schema)

    with op.batch_alter_table("runtime_token", schema=schema) as batch:
        batch.drop_column("last_address")
