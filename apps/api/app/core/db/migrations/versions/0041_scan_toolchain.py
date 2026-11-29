"""security_scan.toolchain: the runtimes and package managers CI installs, read with the lockfiles

Revision ID: 0041
Revises: 0040
"""

import sqlalchemy as sa
from alembic import op

revision = "0041"
down_revision = "0040"
branch_labels = None
depends_on = None


def upgrade() -> None:
    columns = {
        c["name"] for c in sa.inspect(op.get_bind()).get_columns("security_scan")
    }

    if "toolchain" not in columns:
        with op.batch_alter_table("security_scan") as batch:
            batch.add_column(
                sa.Column("toolchain", sa.Text(), nullable=False, server_default="[]")
            )


def downgrade() -> None:
    with op.batch_alter_table("security_scan") as batch:
        batch.drop_column("toolchain")
