"""job.priority: user work is claimed before scheduled work, the sync sweep last

Revision ID: 0037
Revises: 0036
"""

import sqlalchemy as sa
from alembic import op

revision = "0037"
down_revision = "0036"
branch_labels = None
depends_on = None


def upgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    columns = {c["name"] for c in inspector.get_columns("job")}

    if "priority" not in columns:
        with op.batch_alter_table("job") as batch:
            batch.add_column(
                sa.Column("priority", sa.Integer(), nullable=False, server_default="2")
            )

    if "ix_job_claim" not in {i["name"] for i in inspector.get_indexes("job")}:
        op.create_index("ix_job_claim", "job", ["status", "priority", "created_at"])


def downgrade() -> None:
    op.drop_index("ix_job_claim", table_name="job")

    with op.batch_alter_table("job") as batch:
        batch.drop_column("priority")
