"""app_config.held: the deploy targets and branch protection a sync keeps back while a freeze holds a scope they serve

Revision ID: 0063
Revises: 0062
"""

import sqlalchemy as sa
from alembic import op

revision = "0063"
down_revision = "0062"
branch_labels = None
depends_on = None


def upgrade() -> None:
    columns = {c["name"] for c in sa.inspect(op.get_bind()).get_columns("app_config")}

    if "held" in columns:
        return

    with op.batch_alter_table("app_config") as batch:
        batch.add_column(sa.Column("held", sa.Text(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("app_config") as batch:
        batch.drop_column("held")
