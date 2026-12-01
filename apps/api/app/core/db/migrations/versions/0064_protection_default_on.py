"""protection_default.enforce defaults to true: git-flow is enforced in every organization unless it turns it off

Revision ID: 0064
Revises: 0063
"""

import sqlalchemy as sa
from alembic import op

revision = "0064"
down_revision = "0063"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("protection_default") as batch:
        batch.alter_column(
            "enforce",
            existing_type=sa.Boolean(),
            existing_nullable=False,
            server_default=sa.true(),
        )


def downgrade() -> None:
    with op.batch_alter_table("protection_default") as batch:
        batch.alter_column(
            "enforce",
            existing_type=sa.Boolean(),
            existing_nullable=False,
            server_default=sa.false(),
        )
