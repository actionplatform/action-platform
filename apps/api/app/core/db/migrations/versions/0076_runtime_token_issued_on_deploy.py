"""runtime_token.issued_on_deploy: the tokens the platform minted for a deploy, rotated on the next one

Revision ID: 0076
Revises: 0075
"""

import sqlalchemy as sa
from alembic import op

revision = "0076"
down_revision = "0075"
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

    if "issued_on_deploy" in columns:
        return

    with op.batch_alter_table("runtime_token", schema=schema) as batch:
        batch.add_column(
            sa.Column(
                "issued_on_deploy",
                sa.Boolean(),
                nullable=False,
                server_default=sa.false(),
            )
        )


def downgrade() -> None:
    with op.batch_alter_table("runtime_token", schema=_schema()) as batch:
        batch.drop_column("issued_on_deploy")
