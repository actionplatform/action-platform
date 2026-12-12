"""rate_limit_counter: rate limit counters shared by every API process and replica

Revision ID: 0072
Revises: 0071
"""

import sqlalchemy as sa
from alembic import op

revision = "0072"
down_revision = "0071"
branch_labels = None
depends_on = None


def upgrade() -> None:
    if sa.inspect(op.get_bind()).has_table("rate_limit_counter"):
        return

    op.create_table(
        "rate_limit_counter",
        sa.Column("name", sa.String(length=64), nullable=False),
        sa.Column("key", sa.String(length=255), nullable=False),
        sa.Column("window_start", sa.BigInteger(), nullable=False),
        sa.Column("hits", sa.Integer(), nullable=False),
        sa.Column("expires_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("name", "key", "window_start"),
    )
    op.create_index(
        "ix_rate_limit_counter_expires", "rate_limit_counter", ["expires_at"]
    )


def downgrade() -> None:
    op.drop_table("rate_limit_counter")
