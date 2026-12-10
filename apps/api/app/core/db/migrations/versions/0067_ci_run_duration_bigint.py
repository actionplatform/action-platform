"""ci_run.duration_ms as a big integer — a run's span in milliseconds passes 32 bits after about 24.8 days

Revision ID: 0067
Revises: 0066
"""

import sqlalchemy as sa
from alembic import op

revision = "0067"
down_revision = "0066"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("ci_run") as batch:
        batch.alter_column(
            "duration_ms",
            type_=sa.BigInteger(),
            existing_type=sa.Integer(),
            existing_nullable=True,
        )


def downgrade() -> None:
    with op.batch_alter_table("ci_run") as batch:
        batch.alter_column(
            "duration_ms",
            type_=sa.Integer(),
            existing_type=sa.BigInteger(),
            existing_nullable=True,
        )
