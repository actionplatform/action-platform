"""runtime_token.allowed_cidrs: the networks a runtime token may be read from, comma-separated; empty for anywhere

Revision ID: 0074
Revises: 0073
"""

import sqlalchemy as sa
from alembic import op

revision = "0074"
down_revision = "0073"
branch_labels = None
depends_on = None

SCHEMA = "services"


def _schema() -> str | None:
    return SCHEMA if op.get_bind().dialect.name == "postgresql" else None


def upgrade() -> None:
    schema = _schema()
    columns = {
        c["name"]
        for c in sa.inspect(op.get_bind()).get_columns("runtime_token", schema=schema)
    }

    if "allowed_cidrs" in columns:
        return

    with op.batch_alter_table("runtime_token", schema=schema) as batch:
        batch.add_column(
            sa.Column("allowed_cidrs", sa.Text(), nullable=False, server_default="")
        )


def downgrade() -> None:
    with op.batch_alter_table("runtime_token", schema=_schema()) as batch:
        batch.drop_column("allowed_cidrs")
