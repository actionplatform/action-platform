"""deployment_step: the job that ran each step, so its log can be read

Revision ID: 0034
Revises: 0033
"""

import sqlalchemy as sa
from alembic import op

revision = "0034"
down_revision = "0033"
branch_labels = None
depends_on = None


def upgrade() -> None:
    columns = {
        c["name"] for c in sa.inspect(op.get_bind()).get_columns("deployment_step")
    }

    if "job_id" not in columns:
        with op.batch_alter_table("deployment_step") as batch:
            batch.add_column(sa.Column("job_id", sa.String(length=36), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("deployment_step") as batch:
        batch.drop_column("job_id")
