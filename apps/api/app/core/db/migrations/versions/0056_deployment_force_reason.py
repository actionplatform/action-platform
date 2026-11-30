"""deployment.force_reason: why a deploy was forced past a blocked readiness, as the person who forced it wrote it

Revision ID: 0056
Revises: 0055
"""

import sqlalchemy as sa
from alembic import op

revision = "0056"
down_revision = "0055"
branch_labels = None
depends_on = None


def upgrade() -> None:
    columns = {c["name"] for c in sa.inspect(op.get_bind()).get_columns("deployment")}

    if "force_reason" not in columns:
        with op.batch_alter_table("deployment") as batch:
            batch.add_column(sa.Column("force_reason", sa.Text(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("deployment") as batch:
        batch.drop_column("force_reason")
