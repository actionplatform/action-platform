"""deployment.skipped_gates: the gates of the target's workflow a deploy skipped, its reason kept in force_reason

Revision ID: 0065
Revises: 0064
"""

import sqlalchemy as sa
from alembic import op

revision = "0065"
down_revision = "0064"
branch_labels = None
depends_on = None


def upgrade() -> None:
    columns = {c["name"] for c in sa.inspect(op.get_bind()).get_columns("deployment")}

    if "skipped_gates" not in columns:
        with op.batch_alter_table("deployment") as batch:
            batch.add_column(sa.Column("skipped_gates", sa.Text(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("deployment") as batch:
        batch.drop_column("skipped_gates")
