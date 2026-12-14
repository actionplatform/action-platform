"""context_entry.state and session_id: an agent session's summary is kept as a proposed entry until a person saves it

Revision ID: 0082
Revises: 0081
"""

import sqlalchemy as sa
from alembic import op

revision = "0082"
down_revision = "0081"
branch_labels = None
depends_on = None

SCHEMA = "context"
TABLE = "context_entry"


def _schema() -> str | None:
    return SCHEMA if op.get_bind().dialect.name == "postgresql" else None


def upgrade() -> None:
    schema = _schema()
    columns = {
        c["name"] for c in sa.inspect(op.get_bind()).get_columns(TABLE, schema=schema)
    }

    with op.batch_alter_table(TABLE, schema=schema) as batch:
        if "state" not in columns:
            batch.add_column(
                sa.Column(
                    "state",
                    sa.String(length=16),
                    nullable=False,
                    server_default="saved",
                )
            )

        if "session_id" not in columns:
            batch.add_column(
                sa.Column("session_id", sa.String(length=36), nullable=True)
            )


def downgrade() -> None:
    with op.batch_alter_table(TABLE, schema=_schema()) as batch:
        batch.drop_column("session_id")
        batch.drop_column("state")
