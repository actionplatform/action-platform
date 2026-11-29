"""vulnerability_finding.dev: whether the vulnerable package is only a development dependency

Revision ID: 0040
Revises: 0039
"""

import sqlalchemy as sa
from alembic import op

revision = "0040"
down_revision = "0039"
branch_labels = None
depends_on = None


def upgrade() -> None:
    columns = {
        c["name"]
        for c in sa.inspect(op.get_bind()).get_columns("vulnerability_finding")
    }

    if "dev" not in columns:
        with op.batch_alter_table("vulnerability_finding") as batch:
            batch.add_column(sa.Column("dev", sa.Boolean(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("vulnerability_finding") as batch:
        batch.drop_column("dev")
